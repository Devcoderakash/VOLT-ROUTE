import 'dart:async';
import 'dart:math' as math;

import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:package_info_plus/package_info_plus.dart';

import '../../core/theme/volt_theme.dart';

enum SplashDestination {
  onboarding,
  home,
  addVehicle,
  login,
}

class SplashScreen extends StatefulWidget {
  final Future<SplashDestination> Function() resolveRoute;
  final SplashDestination Function()? fallbackRoute;
  final Widget Function(SplashDestination destination) buildNextScreen;
  final VoidCallback? onFirstFrame;
  final Duration animationDuration;
  final Duration maxTimeout;

  const SplashScreen({
    super.key,
    required this.resolveRoute,
    required this.buildNextScreen,
    this.fallbackRoute,
    this.onFirstFrame,
    this.animationDuration = const Duration(milliseconds: 2200),
    this.maxTimeout = const Duration(seconds: 6),
  });

  @override
  State<SplashScreen> createState() => _SplashScreenState();
}

class _SplashScreenState extends State<SplashScreen> with TickerProviderStateMixin {
  late final AnimationController _controller;
  late final AnimationController _waitPulseController;

  bool _reduceMotionResolved = false;
  bool _reduceMotion = false;
  bool _animCompleted = false;
  bool _startupCompleted = false;
  bool _navigated = false;
  SplashDestination? _resolvedDestination;
  String? _versionLabel;
  Timer? _maxTimer;

  @override
  void initState() {
    super.initState();
    _lockPortrait();

    _controller = AnimationController(vsync: this, duration: widget.animationDuration);
    _waitPulseController = AnimationController(
      vsync: this,
      duration: const Duration(milliseconds: 900),
    );

    _controller.addStatusListener((status) {
      if (status == AnimationStatus.completed) {
        _animCompleted = true;
        if (!_startupCompleted && mounted) {
          _waitPulseController.repeat(reverse: true);
        }
        _tryNavigate();
      }
    });

    WidgetsBinding.instance.addPostFrameCallback((_) {
      widget.onFirstFrame?.call();
    });

    _loadVersion();
    _startResolveFuture();
    _maxTimer = Timer(widget.maxTimeout, _forceNavigateOnTimeout);
  }

  @override
  void didChangeDependencies() {
    super.didChangeDependencies();
    if (!_reduceMotionResolved) {
      _reduceMotionResolved = true;
      _reduceMotion = MediaQuery.maybeDisableAnimationsOf(context) ?? false;
      if (_reduceMotion) {
        _controller.duration = const Duration(milliseconds: 350);
      }
      _controller.forward();
    }
  }

  void _lockPortrait() {
    try {
      SystemChrome.setPreferredOrientations(const [DeviceOrientation.portraitUp]);
    } catch (_) {}
  }

  void _restoreOrientations() {
    try {
      SystemChrome.setPreferredOrientations(DeviceOrientation.values);
    } catch (_) {}
  }

  Future<void> _loadVersion() async {
    try {
      final info = await PackageInfo.fromPlatform();
      if (!mounted) return;
      final ver = info.buildNumber.isNotEmpty ? 'v${info.version}+${info.buildNumber}' : 'v${info.version}';
      setState(() => _versionLabel = ver);
    } catch (_) {
      if (mounted) {
        setState(() => _versionLabel = 'v1.0.0');
      }
    }
  }

  Future<void> _startResolveFuture() async {
    try {
      final dest = await widget.resolveRoute();
      _resolvedDestination = dest;
    } catch (_) {
      _resolvedDestination = widget.fallbackRoute?.call() ?? SplashDestination.login;
    } finally {
      _startupCompleted = true;
      _waitPulseController.stop();
      _tryNavigate();
    }
  }

  void _forceNavigateOnTimeout() {
    if (_navigated || !mounted) return;
    _animCompleted = true;
    _startupCompleted = true;
    _resolvedDestination ??= widget.fallbackRoute?.call() ?? SplashDestination.login;
    _navigateTo(_resolvedDestination!);
  }

  void _tryNavigate() {
    if (_navigated || !mounted) return;
    if (_animCompleted && _startupCompleted && _resolvedDestination != null) {
      _navigateTo(_resolvedDestination!);
    }
  }

  void _navigateTo(SplashDestination dest) {
    if (_navigated || !mounted) return;
    _navigated = true;
    _maxTimer?.cancel();
    _restoreOrientations();

    Navigator.of(context).pushReplacement(
      PageRouteBuilder<void>(
        transitionDuration: Duration(milliseconds: _reduceMotion ? 180 : 420),
        pageBuilder: (_, _, _) => widget.buildNextScreen(dest),
        transitionsBuilder: (_, animation, _, child) => FadeTransition(
          opacity: CurvedAnimation(parent: animation, curve: Curves.easeOut),
          child: child,
        ),
      ),
    );
  }

  @override
  void dispose() {
    _maxTimer?.cancel();
    _controller.dispose();
    _waitPulseController.dispose();
    _restoreOrientations();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    return Semantics(
      label: 'VoltRoute is loading',
      container: true,
      explicitChildNodes: true,
      child: Scaffold(
        backgroundColor: VoltColors.bg,
        body: SafeArea(
          child: LayoutBuilder(
            builder: (context, constraints) {
              return AnimatedBuilder(
                animation: Listenable.merge([_controller, _waitPulseController]),
                builder: (context, _) {
                  final t = _controller.value;

                  if (_reduceMotion) {
                    return Opacity(
                      opacity: Curves.easeOut.transform(t),
                      child: _buildStaticContent(constraints),
                    );
                  }

                  // Stage 1 (0.00 -> 0.28): Logo scale + glow pulse
                  final logoT = Interval(0.0, 0.28, curve: Curves.easeOutBack).transform(t);
                  final logoScale = 0.86 + (0.14 * logoT);
                  final glowAlpha = (0.18 + 0.20 * math.sin(logoT * math.pi)).clamp(0.12, 0.38);

                  // Stage 2 (0.24 -> 0.62): Route line drawing to pin + sparkle
                  final routeT = Interval(0.24, 0.62, curve: Curves.easeInOutCubic).transform(t);

                  // Stage 3 (0.55 -> 0.86): Title & tagline fade/slide
                  final textT = Interval(0.55, 0.86, curve: Curves.easeOutCubic).transform(t);
                  final subT = Interval(0.68, 0.92, curve: Curves.easeOut).transform(t);

                  // Stage 4 (0.00 -> 1.00): Battery fill progress + waiting pulse
                  final barFill = Interval(0.0, 1.0, curve: Curves.easeInOut).transform(t);
                  final waiting = _animCompleted && !_startupCompleted;

                  return Padding(
                    padding: const EdgeInsets.symmetric(horizontal: 28, vertical: 20),
                    child: Column(
                      children: [
                        const Spacer(flex: 3),

                        // Centered Logo continuing seamlessly from native splash
                        Transform.scale(
                          scale: logoScale,
                          child: Container(
                            width: 112,
                            height: 112,
                            decoration: BoxDecoration(
                              borderRadius: BorderRadius.circular(28),
                              boxShadow: [
                                BoxShadow(
                                  color: VoltColors.emerald.withValues(alpha: glowAlpha * 0.7),
                                  blurRadius: 28,
                                  spreadRadius: 2,
                                  offset: const Offset(0, 8),
                                ),
                              ],
                            ),
                            child: Image.asset(
                              'assets/branding/voltroute_icon_fg.png',
                              fit: BoxFit.contain,
                              errorBuilder: (_, _, _) => Container(
                                decoration: BoxDecoration(
                                  borderRadius: BorderRadius.circular(28),
                                  gradient: const LinearGradient(
                                    colors: [Color(0xFF10B981), VoltColors.emerald],
                                  ),
                                ),
                                child: const Icon(
                                  Icons.electric_bolt_rounded,
                                  size: 62,
                                  color: Colors.white,
                                ),
                              ),
                            ),
                          ),
                        ),
                        const SizedBox(height: 18),

                        // Animated route path -> charging pin + bolt sparkle
                        SizedBox(
                          width: math.min(220, constraints.maxWidth * 0.68),
                          height: 42,
                          child: CustomPaint(
                            painter: _RouteSparklePainter(progress: routeT),
                          ),
                        ),
                        const SizedBox(height: 14),

                        // Brand title slide + fade + website AI Decision Engine badge
                        Opacity(
                          opacity: textT,
                          child: Transform.translate(
                            offset: Offset(0, 14 * (1 - textT)),
                            child: Column(
                              children: [
                                Text(
                                  'VoltRoute',
                                  textAlign: TextAlign.center,
                                  style: VoltTheme.display(size: 32, color: VoltColors.ink),
                                ),
                                const SizedBox(height: 6),
                                Container(
                                  padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 3),
                                  decoration: BoxDecoration(
                                    color: VoltColors.emeraldSoft,
                                    borderRadius: BorderRadius.circular(99),
                                    border: Border.all(color: VoltColors.emeraldBorder),
                                  ),
                                  child: Text(
                                    'AI Decision Engine',
                                    style: VoltTheme.body(
                                      size: 11.5,
                                      weight: FontWeight.w700,
                                      color: VoltColors.emeraldDark,
                                    ),
                                  ),
                                ),
                              ],
                            ),
                          ),
                        ),
                        const SizedBox(height: 8),

                        // Tagline
                        Opacity(
                          opacity: subT,
                          child: Text(
                            'Never run out of charge.',
                            textAlign: TextAlign.center,
                            style: VoltTheme.body(size: 14.5, color: VoltColors.inkSecondary),
                          ),
                        ),

                        const Spacer(flex: 3),

                        // Battery-style progress capsule
                        _BatteryProgressBar(
                          progress: barFill,
                          waiting: waiting,
                          pulse: _waitPulseController.value,
                        ),
                        const SizedBox(height: 14),

                        Text(
                          _versionLabel ?? '',
                          style: VoltTheme.body(size: 11, color: VoltColors.inkMuted),
                        ),
                      ],
                    ),
                  );
                },
              );
            },
          ),
        ),
      ),
    );
  }

  Widget _buildStaticContent(BoxConstraints constraints) {
    return Padding(
      padding: const EdgeInsets.symmetric(horizontal: 28, vertical: 20),
      child: Column(
        children: [
          const Spacer(flex: 3),
          SizedBox(
            width: 112,
            height: 112,
            child: Image.asset(
              'assets/branding/voltroute_icon_fg.png',
              fit: BoxFit.contain,
              errorBuilder: (_, _, _) => const Icon(
                Icons.electric_bolt_rounded,
                size: 68,
                color: VoltColors.emeraldBright,
              ),
            ),
          ),
          const SizedBox(height: 18),
          SizedBox(
            width: math.min(220, constraints.maxWidth * 0.68),
            height: 42,
            child: CustomPaint(painter: const _RouteSparklePainter(progress: 1.0)),
          ),
          const SizedBox(height: 14),
          Text('VoltRoute', style: VoltTheme.display(size: 32, color: VoltColors.ink)),
          const SizedBox(height: 6),
          Text(
            'Never run out of charge.',
            style: VoltTheme.body(size: 14.5, color: VoltColors.inkSecondary),
          ),
          const Spacer(flex: 3),
          const _BatteryProgressBar(progress: 1.0, waiting: false, pulse: 0),
          const SizedBox(height: 14),
          Text(
            _versionLabel ?? '',
            style: VoltTheme.body(size: 11, color: VoltColors.inkMuted),
          ),
        ],
      ),
    );
  }
}

class _BatteryProgressBar extends StatelessWidget {
  final double progress;
  final bool waiting;
  final double pulse;

  const _BatteryProgressBar({
    required this.progress,
    required this.waiting,
    required this.pulse,
  });

  @override
  Widget build(BuildContext context) {
    final fillRatio = waiting ? (0.75 + 0.25 * pulse) : progress.clamp(0.06, 1.0);
    return Row(
      mainAxisAlignment: MainAxisAlignment.center,
      children: [
        Container(
          width: 196,
          height: 11,
          padding: const EdgeInsets.all(2),
          decoration: BoxDecoration(
            color: VoltColors.surface,
            borderRadius: BorderRadius.circular(99),
            border: Border.all(color: VoltColors.borderStrong),
          ),
          child: Align(
            alignment: Alignment.centerLeft,
            child: FractionallySizedBox(
              widthFactor: fillRatio,
              child: Container(
                decoration: BoxDecoration(
                  borderRadius: BorderRadius.circular(99),
                  gradient: LinearGradient(
                    colors: waiting
                        ? [VoltColors.emeraldDark, VoltColors.emeraldBright]
                        : [VoltColors.emerald, VoltColors.emeraldBright],
                  ),
                ),
              ),
            ),
          ),
        ),
        const SizedBox(width: 2),
        Container(
          width: 3,
          height: 6,
          decoration: BoxDecoration(
            color: VoltColors.borderStrong,
            borderRadius: BorderRadius.circular(2),
          ),
        ),
      ],
    );
  }
}

class _RouteSparklePainter extends CustomPainter {
  final double progress;

  const _RouteSparklePainter({required this.progress});

  @override
  void paint(Canvas canvas, Size size) {
    final startX = 16.0;
    final endX = size.width - 20.0;
    final baseY = size.height * 0.64;

    // Subtle track guide
    final guidePaint = Paint()
      ..color = VoltColors.border
      ..style = PaintingStyle.stroke
      ..strokeWidth = 2.0
      ..strokeCap = StrokeCap.round;

    final path = Path()
      ..moveTo(startX, baseY)
      ..cubicTo(
        startX + (endX - startX) * 0.35,
        baseY - 14,
        startX + (endX - startX) * 0.65,
        baseY + 12,
        endX,
        baseY - 2,
      );
    canvas.drawPath(path, guidePaint);

    // Animated emerald route draw (first 78% of route progress)
    final lineT = (progress / 0.78).clamp(0.0, 1.0);
    final linePaint = Paint()
      ..color = VoltColors.emeraldBright
      ..style = PaintingStyle.stroke
      ..strokeWidth = 3.0
      ..strokeCap = StrokeCap.round;

    for (final metric in path.computeMetrics()) {
      final extract = metric.extractPath(0, metric.length * lineT);
      canvas.drawPath(extract, linePaint);
    }

    // Origin dot
    final dotPaint = Paint()..color = VoltColors.emerald;
    canvas.drawCircle(Offset(startX, baseY), 4.5, dotPaint);

    // Destination pin & bolt sparkle (final 22%)
    final pinAlpha = ((progress - 0.55) / 0.30).clamp(0.0, 1.0);
    if (pinAlpha > 0) {
      final pinCenter = Offset(endX, baseY - 10);
      final pinPaint = Paint()
        ..color = VoltColors.emerald.withValues(alpha: pinAlpha)
        ..style = PaintingStyle.fill;
      canvas.drawCircle(pinCenter, 7.5, pinPaint);

      final tipPath = Path()
        ..moveTo(pinCenter.dx - 5.5, pinCenter.dy + 3)
        ..lineTo(pinCenter.dx + 5.5, pinCenter.dy + 3)
        ..lineTo(pinCenter.dx, baseY + 1)
        ..close();
      canvas.drawPath(tipPath, pinPaint);

      // Tiny dark inner dot
      canvas.drawCircle(
        pinCenter,
        2.6,
        Paint()..color = VoltColors.bg.withValues(alpha: pinAlpha),
      );
    }

    final sparkT = ((progress - 0.78) / 0.22).clamp(0.0, 1.0);
    if (sparkT > 0) {
      final sCenter = Offset(endX + 10, baseY - 20);
      final r = 5.5 * math.sin(sparkT * math.pi * 0.75);
      final sparkPaint = Paint()
        ..color = VoltColors.emeraldBright.withValues(alpha: sparkT)
        ..strokeWidth = 1.8
        ..strokeCap = StrokeCap.round;
      canvas.drawLine(Offset(sCenter.dx - r, sCenter.dy), Offset(sCenter.dx + r, sCenter.dy), sparkPaint);
      canvas.drawLine(Offset(sCenter.dx, sCenter.dy - r), Offset(sCenter.dx, sCenter.dy + r), sparkPaint);
    }
  }

  @override
  bool shouldRepaint(_RouteSparklePainter oldDelegate) => oldDelegate.progress != progress;
}
