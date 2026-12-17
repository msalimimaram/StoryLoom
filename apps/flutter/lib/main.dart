import 'package:flutter/material.dart';
import 'package:flutter_localizations/flutter_localizations.dart';

void main() => runApp(const StoryLoomApp());

class StoryLoomApp extends StatelessWidget {
  const StoryLoomApp({super.key});
  @override
  Widget build(BuildContext context) => MaterialApp(
    title: 'StoryLoom',
    debugShowCheckedModeBanner: false,
    supportedLocales: const [Locale('en'), Locale('fa')],
    localizationsDelegates: const [GlobalMaterialLocalizations.delegate, GlobalWidgetsLocalizations.delegate, GlobalCupertinoLocalizations.delegate],
    theme: ThemeData(colorScheme: ColorScheme.fromSeed(seedColor: const Color(0xFFBD5B3E)), useMaterial3: true),
    home: const WelcomeScreen(),
  );
}

class WelcomeScreen extends StatelessWidget {
  const WelcomeScreen({super.key});
  @override
  Widget build(BuildContext context) => Scaffold(
    backgroundColor: const Color(0xFFF5F4EE),
    body: Center(child: ConstrainedBox(constraints: const BoxConstraints(maxWidth: 560), child: Padding(padding: const EdgeInsets.all(32), child: Column(mainAxisAlignment: MainAxisAlignment.center, crossAxisAlignment: CrossAxisAlignment.start, children: [
      Text('STORYLOOM', style: Theme.of(context).textTheme.labelLarge?.copyWith(letterSpacing: 3, color: const Color(0xFFBD5B3E))),
      const SizedBox(height: 24),
      Text('Every great book begins somewhere.', style: Theme.of(context).textTheme.displaySmall?.copyWith(fontWeight: FontWeight.w600, height: 1.12)),
      const SizedBox(height: 16),
      Text('Your creative workspace for shaping ideas, writing freely, and publishing with care.', style: Theme.of(context).textTheme.bodyLarge),
      const SizedBox(height: 32),
      const Text('The mobile and desktop experience is taking shape.'),
    ])))),
  );
}
