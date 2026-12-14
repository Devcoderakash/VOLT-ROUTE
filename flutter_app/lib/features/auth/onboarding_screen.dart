import 'package:flutter/material.dart';
import 'package:provider/provider.dart';

import '../../core/theme/volt_theme.dart';
import '../../shared/volt_widgets.dart';
import 'auth_provider.dart';

class OnboardingScreen extends StatefulWidget {
  const OnboardingScreen({super.key});

  @override
  State<OnboardingScreen> createState() => _OnboardingScreenState();
}

class _OnboardingSlide {
  final IconData icon;
  final Color accent;
  final String title;
  final String body;

  const _OnboardingSlide({
    required this.icon,
    required this.accent,
    required this.title,
    required this.body,
  });
}

class _OnboardingScreenState extends State<OnboardingScreen> {
  final PageController _controller = PageController();
  int _page = 0;

  static const List<_OnboardingSlide> _slides = [
    _OnboardingSlide(
      icon: Icons.bolt_rounded,
      accent: VoltColors.emeraldBright,
      title: 'Reachable Chargers First',
      body:
          'Smart ranking checks your real battery %, vehicle connector, travel ETA, wait time, and per-kWh cost so every stop matches your EV.',
    ),
    _OnboardingSlide(
      icon: Icons.sos_rounded,
      accent: VoltColors.emergencyRed,
      title: 'Never Stranded Under 15%',
      body:
          'Rescue mode prioritizes fast DC within range and unlocks nearby open verified community hosts whenever public chargers are too far.',
    ),
    _OnboardingSlide(
      icon: Icons.qr_code_2_rounded,
      accent: VoltColors.hostOrange,
      title: 'Book, Charge & Pay by UPI',
      body:
          'Reserve public slots instantly or request a host bay with a live 2-minute countdown, then pay straight through any UPI app.',
    ),
  ];

  @override
  void dispose() {
    _controller.dispose();
    super.dispose();
  }

  Future<void> _finish() async {
    await context.read<AuthProvider>().completeOnboarding();
  }

  @override
  Widget build(BuildContext context) {
    final isLast = _page == _slides.length - 1;
    return Scaffold(
      body: SafeArea(
        child: Padding(
          padding: const EdgeInsets.fromLTRB(22, 14, 22, 24),
          child: Column(
            children: [
              Row(
                children: [
                  const Expanded(child: VoltBrandLogo(size: 36, showPill: true)),
                  TextButton(
                    onPressed: _finish,
                    child: const Text('Skip'),
                  ),
                ],
              ),
              Expanded(
                child: PageView.builder(
                  controller: _controller,
                  itemCount: _slides.length,
                  onPageChanged: (idx) => setState(() => _page = idx),
                  itemBuilder: (_, idx) {
                    final s = _slides[idx];
                    return Column(
                      mainAxisAlignment: MainAxisAlignment.center,
                      children: [
                        Container(
                          width: 112,
                          height: 112,
                          decoration: BoxDecoration(
                            color: s.accent.withValues(alpha: 0.14),
                            shape: BoxShape.circle,
                            border: Border.all(color: s.accent.withValues(alpha: 0.45), width: 1.5),
                          ),
                          child: Icon(s.icon, size: 54, color: s.accent),
                        ),
                        const SizedBox(height: 32),
                        Text(
                          s.title,
                          textAlign: TextAlign.center,
                          style: VoltTheme.display(size: 28, height: 1.15),
                        ),
                        const SizedBox(height: 14),
                        Text(
                          s.body,
                          textAlign: TextAlign.center,
                          style: VoltTheme.body(
                            size: 15,
                            color: VoltColors.inkSecondary,
                            height: 1.55,
                          ),
                        ),
                      ],
                    );
                  },
                ),
              ),
              Row(
                mainAxisAlignment: MainAxisAlignment.center,
                children: List.generate(
                  _slides.length,
                  (i) => AnimatedContainer(
                    duration: const Duration(milliseconds: 200),
                    width: i == _page ? 26 : 8,
                    height: 8,
                    margin: const EdgeInsets.symmetric(horizontal: 4),
                    decoration: BoxDecoration(
                      color: i == _page ? VoltColors.emerald : VoltColors.borderStrong,
                      borderRadius: BorderRadius.circular(99),
                    ),
                  ),
                ),
              ),
              const SizedBox(height: 22),
              SizedBox(
                width: double.infinity,
                child: FilledButton(
                  onPressed: () {
                    if (isLast) {
                      _finish();
                    } else {
                      _controller.nextPage(
                        duration: const Duration(milliseconds: 260),
                        curve: Curves.easeOut,
                      );
                    }
                  },
                  child: Text(isLast ? 'Get started' : 'Next'),
                ),
              ),
            ],
          ),
        ),
      ),
    );
  }
}
