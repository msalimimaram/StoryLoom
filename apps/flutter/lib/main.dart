import 'dart:async';
import 'dart:convert';

import 'package:flutter/material.dart';
import 'package:flutter_localizations/flutter_localizations.dart';

import 'api_client.dart';

void main() => runApp(const StoryLoomApp());

class StoryLoomApp extends StatefulWidget {
  const StoryLoomApp({super.key});

  @override
  State<StoryLoomApp> createState() => _StoryLoomAppState();
}

class _StoryLoomAppState extends State<StoryLoomApp> {
  final StoryLoomApi api = StoryLoomApi();
  Locale locale = const Locale('en');
  Map<String, dynamic>? user;
  bool loading = true;

  @override
  void initState() {
    super.initState();
    _restoreSession();
  }

  Future<void> _restoreSession() async {
    final token = await api.storage.read(key: 'storyloom_access');
    if (token != null) {
      try {
        user = await api.requestJson('GET', 'auth/me/') as Map<String, dynamic>;
      } catch (_) {
        await api.storage.delete(key: 'storyloom_access');
        await api.storage.delete(key: 'storyloom_refresh');
      }
    }
    if (mounted) setState(() => loading = false);
  }

  void _authenticated(Map<String, dynamic> account) => setState(() => user = account);

  Future<void> _signOut() async {
    await api.logout();
    if (mounted) setState(() => user = null);
  }

  void _toggleLocale() {
    setState(() => locale = locale.languageCode == 'en' ? const Locale('fa') : const Locale('en'));
  }

  @override
  Widget build(BuildContext context) {
    final isFa = locale.languageCode == 'fa';
    return MaterialApp(
      title: 'StoryLoom',
      debugShowCheckedModeBanner: false,
      locale: locale,
      supportedLocales: const [Locale('en'), Locale('fa')],
      localizationsDelegates: const [
        GlobalMaterialLocalizations.delegate,
        GlobalWidgetsLocalizations.delegate,
        GlobalCupertinoLocalizations.delegate,
      ],
      theme: ThemeData(
        colorScheme: ColorScheme.fromSeed(seedColor: const Color(0xFFBD5B3E)),
        scaffoldBackgroundColor: const Color(0xFFF5F4EE),
        useMaterial3: true,
        inputDecorationTheme: const InputDecorationTheme(border: OutlineInputBorder()),
      ),
      home: loading
          ? const Scaffold(body: Center(child: CircularProgressIndicator()))
          : user == null
              ? AuthScreen(api: api, isFa: isFa, onToggleLocale: _toggleLocale, onAuthenticated: _authenticated)
              : LibraryScreen(api: api, user: user!, isFa: isFa, onToggleLocale: _toggleLocale, onSignOut: _signOut),
    );
  }
}

class AuthScreen extends StatefulWidget {
  const AuthScreen({
    required this.api,
    required this.isFa,
    required this.onToggleLocale,
    required this.onAuthenticated,
    super.key,
  });

  final StoryLoomApi api;
  final bool isFa;
  final VoidCallback onToggleLocale;
  final ValueChanged<Map<String, dynamic>> onAuthenticated;

  @override
  State<AuthScreen> createState() => _AuthScreenState();
}

class _AuthScreenState extends State<AuthScreen> {
  final username = TextEditingController();
  final email = TextEditingController();
  final password = TextEditingController();
  bool registering = false;
  bool busy = false;
  String error = '';

  @override
  void dispose() {
    username.dispose();
    email.dispose();
    password.dispose();
    super.dispose();
  }

  Future<void> submit() async {
    setState(() { busy = true; error = ''; });
    try {
      if (registering) {
        await widget.api.register(
          username: username.text.trim(),
          email: email.text.trim(),
          password: password.text,
        );
      }
      await widget.api.login(username.text.trim(), password.text);
      final account = await widget.api.requestJson('GET', 'auth/me/') as Map<String, dynamic>;
      widget.onAuthenticated(account);
    } catch (reason) {
      if (mounted) setState(() => error = reason.toString());
    } finally {
      if (mounted) setState(() => busy = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final title = widget.isFa ? 'فضای خلاقانه تو' : 'Your creative workspace';
    return Directionality(
      textDirection: widget.isFa ? TextDirection.rtl : TextDirection.ltr,
      child: Scaffold(
        appBar: AppBar(
          title: const Text('storyloom'),
          actions: [TextButton(onPressed: widget.onToggleLocale, child: Text(widget.isFa ? 'English' : 'فارسی'))],
        ),
        body: Center(
          child: ConstrainedBox(
            constraints: const BoxConstraints(maxWidth: 430),
            child: SingleChildScrollView(
              padding: const EdgeInsets.all(28),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.stretch,
                children: [
                  const Icon(Icons.auto_stories_outlined, size: 48, color: Color(0xFFBD5B3E)),
                  const SizedBox(height: 20),
                  Text(title, style: Theme.of(context).textTheme.headlineMedium, textAlign: TextAlign.center),
                  const SizedBox(height: 8),
                  Text(
                    widget.isFa ? 'از یک ایده تا کتابی برای جهان.' : 'From a first idea to a book ready for the world.',
                    textAlign: TextAlign.center,
                  ),
                  const SizedBox(height: 30),
                  TextField(controller: username, decoration: InputDecoration(labelText: widget.isFa ? 'نام کاربری' : 'Username'), textInputAction: TextInputAction.next, onChanged: (_) => setState(() {})),
                  if (registering) ...[
                    const SizedBox(height: 12),
                    TextField(controller: email, decoration: const InputDecoration(labelText: 'Email'), keyboardType: TextInputType.emailAddress, textInputAction: TextInputAction.next),
                  ],
                  const SizedBox(height: 12),
                  TextField(controller: password, obscureText: true, decoration: InputDecoration(labelText: widget.isFa ? 'گذرواژه' : 'Password'), onChanged: (_) => setState(() {}), onSubmitted: (_) => submit()),
                  if (error.isNotEmpty) Padding(padding: const EdgeInsets.only(top: 12), child: Text(error, style: const TextStyle(color: Colors.red))),
                  const SizedBox(height: 20),
                  FilledButton(
                    onPressed: busy || username.text.trim().isEmpty || password.text.isEmpty ? null : submit,
                    child: busy ? const SizedBox(width: 18, height: 18, child: CircularProgressIndicator(strokeWidth: 2)) : Text(registering ? (widget.isFa ? 'ساخت حساب' : 'Create account') : (widget.isFa ? 'ورود' : 'Sign in')),
                  ),
                  TextButton(
                    onPressed: busy ? null : () => setState(() { registering = !registering; error = ''; }),
                    child: Text(registering ? (widget.isFa ? 'حساب داری؟ ورود' : 'Already have an account? Sign in') : (widget.isFa ? 'حساب جدید بساز' : 'Create a new account')),
                  ),
                ],
              ),
            ),
          ),
        ),
      ),
    );
  }
}

class LibraryScreen extends StatefulWidget {
  const LibraryScreen({
    required this.api,
    required this.user,
    required this.isFa,
    required this.onToggleLocale,
    required this.onSignOut,
    super.key,
  });

  final StoryLoomApi api;
  final Map<String, dynamic> user;
  final bool isFa;
  final VoidCallback onToggleLocale;
  final VoidCallback onSignOut;

  @override
  State<LibraryScreen> createState() => _LibraryScreenState();
}

class _LibraryScreenState extends State<LibraryScreen> {
  List<Map<String, dynamic>> books = [];
  bool loading = true;
  String error = '';

  @override
  void initState() {
    super.initState();
    loadBooks();
  }

  Future<void> loadBooks() async {
    try {
      final result = await widget.api.requestJson('GET', 'books/') as List<dynamic>;
      if (mounted) setState(() { books = result.cast<Map<String, dynamic>>(); loading = false; error = ''; });
    } catch (reason) {
      if (mounted) setState(() { loading = false; error = reason.toString(); });
    }
  }

  Future<void> createBook() async {
    final title = TextEditingController();
    final description = TextEditingController();
    final accepted = await showDialog<bool>(
      context: context,
      builder: (context) => AlertDialog(
        title: Text(widget.isFa ? 'کتاب جدید' : 'New book'),
        content: Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            TextField(controller: title, decoration: InputDecoration(labelText: widget.isFa ? 'عنوان' : 'Title')),
            const SizedBox(height: 10),
            TextField(controller: description, decoration: InputDecoration(labelText: widget.isFa ? 'توضیحات' : 'Description'), maxLines: 3),
          ],
        ),
        actions: [
          TextButton(onPressed: () => Navigator.pop(context, false), child: Text(widget.isFa ? 'انصراف' : 'Cancel')),
          FilledButton(onPressed: () => Navigator.pop(context, true), child: Text(widget.isFa ? 'ساخت' : 'Create')),
        ],
      ),
    );
    if (accepted != true || title.text.trim().isEmpty) {
      title.dispose();
      description.dispose();
      return;
    }
    try {
      await widget.api.requestJson('POST', 'books/', body: {
        'title': title.text.trim(),
        'description': description.text.trim(),
        'language': widget.isFa ? 'fa' : 'en',
        'document': {'schemaVersion': 1, 'direction': 'auto', 'blocks': []},
      });
      await loadBooks();
    } catch (reason) {
      if (mounted) ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text(reason.toString())));
    } finally {
      title.dispose();
      description.dispose();
    }
  }

  @override
  Widget build(BuildContext context) {
    return Directionality(
      textDirection: widget.isFa ? TextDirection.rtl : TextDirection.ltr,
      child: Scaffold(
        appBar: AppBar(
          title: Text(widget.isFa ? 'کتابخانه من' : 'My library'),
          actions: [
            TextButton(onPressed: widget.onToggleLocale, child: Text(widget.isFa ? 'English' : 'فارسی')),
            IconButton(onPressed: widget.onSignOut, icon: const Icon(Icons.logout)),
          ],
        ),
        floatingActionButton: FloatingActionButton.extended(
          onPressed: createBook,
          icon: const Icon(Icons.add),
          label: Text(widget.isFa ? 'کتاب جدید' : 'New book'),
        ),
        body: loading
            ? const Center(child: CircularProgressIndicator())
            : error.isNotEmpty
                ? Center(child: Text(error))
                : RefreshIndicator(
                    onRefresh: loadBooks,
                    child: books.isEmpty
                        ? ListView(children: [const SizedBox(height: 140), Center(child: Text(widget.isFa ? 'کتابخانه هنوز خالی است.' : 'Your library is waiting for its first book.'))])
                        : ListView.separated(
                            padding: const EdgeInsets.all(18),
                            itemCount: books.length,
                            separatorBuilder: (_, __) => const SizedBox(height: 10),
                            itemBuilder: (context, index) {
                              final book = books[index];
                              return Card(
                                child: ListTile(
                                  leading: const CircleAvatar(child: Icon(Icons.menu_book_outlined)),
                                  title: Text(book['title'] as String? ?? ''),
                                  subtitle: Text('${book['status']} · ${book['language']}'),
                                  trailing: const Icon(Icons.chevron_right),
                                  onTap: () => Navigator.push(context, MaterialPageRoute(
                                    builder: (_) => BookScreen(api: widget.api, book: book, userId: widget.user['id'].toString(), isFa: widget.isFa),
                                  )),
                                ),
                              );
                            },
                          ),
                  ),
      ),
    );
  }
}

class BookScreen extends StatefulWidget {
  const BookScreen({required this.api, required this.book, required this.userId, required this.isFa, super.key});

  final StoryLoomApi api;
  final Map<String, dynamic> book;
  final String userId;
  final bool isFa;

  @override
  State<BookScreen> createState() => _BookScreenState();
}

class _BookScreenState extends State<BookScreen> {
  List<Map<String, dynamic>> chapters = [];
  bool loading = true;
  String error = '';

  @override
  void initState() {
    super.initState();
    loadChapters();
  }

  Future<void> loadChapters() async {
    try {
      final result = await widget.api.requestJson('GET', 'chapters/') as List<dynamic>;
      if (mounted) {
        setState(() {
          chapters = result.cast<Map<String, dynamic>>()
              .where((chapter) => chapter['book'].toString() == widget.book['id'].toString())
              .toList();
          loading = false;
          error = '';
        });
      }
    } catch (reason) {
      if (mounted) setState(() { loading = false; error = reason.toString(); });
    }
  }

  Future<void> addChapter() async {
    final title = TextEditingController();
    final accepted = await showDialog<bool>(
      context: context,
      builder: (context) => AlertDialog(
        title: Text(widget.isFa ? 'افزودن فصل' : 'Add chapter'),
        content: TextField(controller: title, autofocus: true, decoration: InputDecoration(labelText: widget.isFa ? 'عنوان فصل' : 'Chapter title')),
        actions: [
          TextButton(onPressed: () => Navigator.pop(context, false), child: Text(widget.isFa ? 'انصراف' : 'Cancel')),
          FilledButton(onPressed: () => Navigator.pop(context, true), child: Text(widget.isFa ? 'افزودن' : 'Add')),
        ],
      ),
    );
    if (accepted != true || title.text.trim().isEmpty) {
      title.dispose();
      return;
    }
    try {
      await widget.api.requestJson('POST', 'chapters/', body: {
        'book': widget.book['id'],
        'title': title.text.trim(),
        'position': chapters.length,
      });
      await loadChapters();
    } catch (reason) {
      if (mounted) ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text(reason.toString())));
    } finally {
      title.dispose();
    }
  }

  @override
  Widget build(BuildContext context) {
    return Directionality(
      textDirection: widget.isFa ? TextDirection.rtl : TextDirection.ltr,
      child: Scaffold(
        appBar: AppBar(title: Text(widget.book['title'] as String? ?? 'StoryLoom')),
        floatingActionButton: FloatingActionButton.extended(
          onPressed: addChapter,
          icon: const Icon(Icons.add),
          label: Text(widget.isFa ? 'فصل جدید' : 'New chapter'),
        ),
        body: loading
            ? const Center(child: CircularProgressIndicator())
            : error.isNotEmpty
                ? Center(child: Text(error))
                : RefreshIndicator(
                    onRefresh: loadChapters,
                    child: chapters.isEmpty
                        ? ListView(children: [const SizedBox(height: 130), Center(child: Text(widget.isFa ? 'از هر نقطه‌ای شروع کن.' : 'Start anywhere. Add your first chapter.'))])
                        : ListView.separated(
                            padding: const EdgeInsets.all(18),
                            itemCount: chapters.length,
                            separatorBuilder: (_, __) => const SizedBox(height: 8),
                            itemBuilder: (context, index) {
                              final chapter = chapters[index];
                              return Card(
                                child: ListTile(
                                  leading: Text('${index + 1}'.padLeft(2, '0')),
                                  title: Text(chapter['title'] as String? ?? ''),
                                  subtitle: Text('${widget.isFa ? 'نسخه' : 'Revision'} ${chapter['revision_number'] ?? 0}'),
                                  onTap: () async {
                                    await Navigator.push(context, MaterialPageRoute(
                                      builder: (_) => ChapterEditorScreen(api: widget.api, chapter: chapter, userId: widget.userId, isFa: widget.isFa),
                                    ));
                                    await loadChapters();
                                  },
                                ),
                              );
                            },
                          ),
                  ),
      ),
    );
  }
}

class ChapterEditorScreen extends StatefulWidget {
  const ChapterEditorScreen({required this.api, required this.chapter, required this.userId, required this.isFa, super.key});

  final StoryLoomApi api;
  final Map<String, dynamic> chapter;
  final String userId;
  final bool isFa;

  @override
  State<ChapterEditorScreen> createState() => _ChapterEditorScreenState();
}

class _ChapterEditorScreenState extends State<ChapterEditorScreen> {
  final Map<String, TextEditingController> controllers = {};
  final Map<String, dynamic> document = {};
  Timer? autosaveTimer;
  Future<void> _draftWriteQueue = Future<void>.value();
  int revision = 0;
  bool dirty = false;
  bool saving = false;
  bool conflict = false;
  bool initialized = false;
  String message = '';
  String recoveryText = '';

  String get chapterId => widget.chapter['id'].toString();
  String get draftKey => 'storyloom_draft_${widget.userId}_$chapterId';

  @override
  void initState() {
    super.initState();
    revision = (widget.chapter['revision_number'] as num?)?.toInt() ?? 0;
    _initialize();
    autosaveTimer = Timer.periodic(const Duration(seconds: 60), (_) {
      if (dirty && !saving && !conflict) save();
    });
  }

  Future<void> _initialize() async {
    final serverDocument = Map<String, dynamic>.from(
      jsonDecode(jsonEncode(widget.chapter['document'] ?? {'schemaVersion': 1, 'direction': 'auto', 'blocks': []})) as Map,
    );
    final draft = await widget.api.storage.read(key: draftKey);
    if (draft != null) {
      try {
        final decoded = jsonDecode(draft) as Map<String, dynamic>;
        final baseRevision = (decoded['base_revision'] as num).toInt();
        if (baseRevision == revision) {
          document.addAll(Map<String, dynamic>.from(decoded['document'] as Map));
          dirty = true;
        } else {
          document.addAll(serverDocument);
          final oldDocument = Map<String, dynamic>.from(decoded['document'] as Map);
          recoveryText = (oldDocument['blocks'] as List)
              .map((item) => (item as Map)['text']?.toString() ?? '')
              .where((text) => text.isNotEmpty)
              .join('\n\n');
          conflict = true;
          message = widget.isFa
              ? 'پیش‌نویس محلی بر اساس نسخه قدیمی است؛ برای جلوگیری از بازنویسی، ذخیره خودکار متوقف شد.'
              : 'A local draft is based on an older revision. Autosave is paused to prevent overwriting newer work.';
        }
      } catch (_) {
        document.addAll(serverDocument);
      }
    } else {
      document.addAll(serverDocument);
    }
    document.putIfAbsent('schemaVersion', () => 1);
    document.putIfAbsent('direction', () => 'auto');
    document.putIfAbsent('blocks', () => <dynamic>[]);
    final blocks = List<Map<String, dynamic>>.from((document['blocks'] as List).map((item) => Map<String, dynamic>.from(item as Map)));
    document['blocks'] = blocks;
    for (final block in blocks) {
      final type = block['type'];
      if (type == 'paragraph' || type == 'heading' || type == 'quote' || type == 'formula') {
        final id = block['id'].toString();
        controllers[id] = TextEditingController(text: block['text'] as String? ?? '');
      }
    }
    if (mounted) setState(() => initialized = true);
  }

  void _persistDraft() {
    final snapshot = jsonEncode({
      'base_revision': revision,
      'document': document,
    });
    _draftWriteQueue = _draftWriteQueue
        .catchError((Object _) {})
        .then((_) => widget.api.storage.write(key: draftKey, value: snapshot));
  }

  void _editBlock(String id, String value) {
    final blocks = document['blocks'] as List<Map<String, dynamic>>;
    final index = blocks.indexWhere((block) => block['id'].toString() == id);
    if (index < 0) return;
    blocks[index]['text'] = value;
    setState(() { dirty = true; message = ''; });
    _persistDraft();
  }

  void _addParagraph() {
    final id = DateTime.now().microsecondsSinceEpoch.toString();
    final block = <String, dynamic>{'id': id, 'type': 'paragraph', 'text': ''};
    (document['blocks'] as List<Map<String, dynamic>>).add(block);
    controllers[id] = TextEditingController();
    setState(() { dirty = true; message = ''; });
    _persistDraft();
  }

  Future<void> save() async {
    if (!dirty || saving || conflict) return;
    setState(() { saving = true; message = ''; });
    try {
      final submittedSnapshot = jsonEncode(document);
      final result = await widget.api.requestJson('PATCH', 'chapters/$chapterId/', body: {
        'document': jsonDecode(submittedSnapshot),
        'expected_revision': revision,
      }) as Map<String, dynamic>;
      revision = (result['revision_number'] as num).toInt();
      if (jsonEncode(document) == submittedSnapshot) {
        dirty = false;
        _draftWriteQueue = _draftWriteQueue
            .catchError((Object _) {})
            .then((_) => widget.api.storage.delete(key: draftKey));
        await _draftWriteQueue;
        if (jsonEncode(document) != submittedSnapshot) {
          dirty = true;
          _persistDraft();
        }
      } else {
        dirty = true;
        _persistDraft();
      }
      if (mounted) setState(() => message = widget.isFa ? 'ذخیره شد' : 'Saved');
    } on ApiException catch (reason) {
      if (reason.statusCode == 409) {
        conflict = true;
        recoveryText = (document['blocks'] as List)
            .map((item) => (item as Map)['text']?.toString() ?? '')
            .where((text) => text.isNotEmpty)
            .join('\\n\\n');
      }
      if (mounted) setState(() => message = reason.message);
    } catch (reason) {
      if (mounted) setState(() => message = reason.toString());
    } finally {
      if (mounted) setState(() => saving = false);
    }
  }

  Future<void> _reloadServerVersion() async {
    try {
      final latest = await widget.api.requestJson('GET', 'chapters/$chapterId/') as Map<String, dynamic>;
      final latestDocument = Map<String, dynamic>.from(latest['document'] as Map);
      for (final controller in controllers.values) {
        controller.dispose();
      }
      controllers.clear();
      document
        ..clear()
        ..addAll(latestDocument);
      final blocks = List<Map<String, dynamic>>.from(
        (document['blocks'] as List).map((item) => Map<String, dynamic>.from(item as Map)),
      );
      document['blocks'] = blocks;
      for (final block in blocks) {
        final type = block['type'];
        if (type == 'paragraph' || type == 'heading' || type == 'quote' || type == 'formula') {
          final id = block['id'].toString();
          controllers[id] = TextEditingController(text: block['text'] as String? ?? '');
        }
      }
      revision = (latest['revision_number'] as num).toInt();
      dirty = false;
      conflict = false;
      recoveryText = '';
      await _draftWriteQueue.catchError((Object _) {});
      await widget.api.storage.delete(key: draftKey);
      if (mounted) setState(() => message = widget.isFa ? 'نسخه سرور بارگذاری شد' : 'Latest server version loaded');
    } catch (reason) {
      if (mounted) setState(() => message = reason.toString());
    }
  }

  @override
  void dispose() {
    autosaveTimer?.cancel();
    if (conflict) {
      // Preserve the stale local draft so it can be recovered after reopening.
    } else if (dirty) {
      _persistDraft();
    } else {
      _draftWriteQueue = _draftWriteQueue
          .catchError((Object _) {})
          .then((_) => widget.api.storage.delete(key: draftKey));
    }
    for (final controller in controllers.values) {
      controller.dispose();
    }
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final blocks = initialized ? document['blocks'] as List<Map<String, dynamic>> : <Map<String, dynamic>>[];
    return Directionality(
      textDirection: widget.isFa ? TextDirection.rtl : TextDirection.ltr,
      child: Scaffold(
        appBar: AppBar(
          title: Text(widget.chapter['title'] as String? ?? 'Chapter'),
          actions: [
            IconButton(onPressed: dirty && !saving && !conflict ? save : null, icon: const Icon(Icons.save_outlined), tooltip: widget.isFa ? 'ذخیره' : 'Save'),
          ],
        ),
        floatingActionButton: FloatingActionButton.extended(
          onPressed: initialized && !conflict ? _addParagraph : null,
          icon: const Icon(Icons.add),
          label: Text(widget.isFa ? 'افزودن پاراگراف' : 'Add paragraph'),
        ),
        body: !initialized
            ? const Center(child: CircularProgressIndicator())
            : Column(
                children: [
                  Padding(
                    padding: const EdgeInsets.fromLTRB(16, 8, 16, 0),
                    child: Row(
                      children: [
                        Icon(dirty ? Icons.cloud_upload_outlined : Icons.cloud_done_outlined, size: 17),
                        const SizedBox(width: 8),
                        Expanded(child: Text(message.isNotEmpty ? message : (dirty ? (widget.isFa ? 'تغییرات ذخیره‌نشده' : 'Unsaved changes') : (widget.isFa ? 'همگام‌سازی شد' : 'All changes synced')), style: Theme.of(context).textTheme.labelSmall)),
                        Text('v$revision', style: Theme.of(context).textTheme.labelSmall),
                      ],
                    ),
                  ),
                  if (conflict) Padding(
                    padding: const EdgeInsets.all(12),
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.stretch,
                      children: [
                        Text(widget.isFa ? 'نسخه سرور تغییر کرده است. پیش‌نویس محلی را کپی و پس از بررسی تعارض، در نسخه جدید اعمال کنید.' : 'The server revision changed. Copy your local draft and reconcile it with the newer server version before saving.', style: const TextStyle(color: Colors.red)),
                        if (recoveryText.isNotEmpty) SelectableText(recoveryText),
                        TextButton(onPressed: _reloadServerVersion, child: Text(widget.isFa ? 'بارگذاری نسخه سرور' : 'Reload server version')),
                      ],
                    ),
                  ),
                  Expanded(
                    child: ListView.separated(
                      padding: const EdgeInsets.fromLTRB(16, 16, 16, 90),
                      itemCount: blocks.length,
                      separatorBuilder: (_, __) => const SizedBox(height: 12),
                      itemBuilder: (context, index) {
                        final block = blocks[index];
                        final id = block['id'].toString();
                        final type = block['type']?.toString() ?? 'paragraph';
                        final controller = controllers[id];
                        if (controller == null) {
                          return ListTile(
                            leading: const Icon(Icons.widgets_outlined),
                            title: Text(type),
                            subtitle: Text(widget.isFa ? 'این بلوک در ویرایشگر موبایل حفظ می‌شود.' : 'This rich block is preserved by the mobile editor.'),
                          );
                        }
                        return TextField(
                          controller: controller,
                          readOnly: conflict,
                          minLines: type == 'heading' ? 1 : 3,
                          maxLines: type == 'heading' ? 2 : 8,
                          decoration: InputDecoration(
                            labelText: type,
                            filled: true,
                            fillColor: Colors.white,
                            alignLabelWithHint: true,
                          ),
                          onChanged: (value) => _editBlock(id, value),
                        );
                      },
                    ),
                  ),
                ],
              ),
      ),
    );
  }
}
