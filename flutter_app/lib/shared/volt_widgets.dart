import 'package:flutter/material.dart';

import '../core/theme/volt_theme.dart';

class VoltBrandLogo extends StatelessWidget {
  final double size;
  final bool showPill;
  final String? subtitle;

  const VoltBrandLogo({
    super.key,
    this.size = 38,
    this.showPill = true,
    this.subtitle,
  });

  @override
  Widget build(BuildContext context) {
    return Row(
      mainAxisSize: MainAxisSize.min,
      children: [
        Container(
          width: size,
          height: size,
          decoration: BoxDecoration(
            borderRadius: BorderRadius.circular(size * 0.28),
            gradient: const LinearGradient(
              begin: Alignment.topLeft,
              end: Alignment.bottomRight,
              colors: [Color(0xFF10B981), VoltColors.emerald],
            ),
            boxShadow: [
              BoxShadow(
                color: VoltColors.emerald.withValues(alpha: 0.24),
                blurRadius: 10,
                offset: const Offset(0, 3),
              ),
            ],
          ),
          child: Icon(Icons.bolt_rounded, color: Colors.white, size: size * 0.58),
        ),
        const SizedBox(width: 10),
        Flexible(
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            mainAxisSize: MainAxisSize.min,
            children: [
              FittedBox(
                fit: BoxFit.scaleDown,
                alignment: Alignment.centerLeft,
                child: Row(
                  mainAxisSize: MainAxisSize.min,
                  children: [
                    Text(
                      'VoltRoute',
                      style: VoltTheme.display(size: size >= 40 ? 21 : 18, color: VoltColors.ink),
                    ),
                    if (showPill) ...[
                      const SizedBox(width: 6),
                      Container(
                        padding: const EdgeInsets.symmetric(horizontal: 7, vertical: 2),
                        decoration: BoxDecoration(
                          color: VoltColors.emeraldSoft,
                          borderRadius: BorderRadius.circular(99),
                          border: Border.all(color: VoltColors.emeraldBorder),
                        ),
                        child: Text(
                          'AI Engine',
                          style: VoltTheme.body(
                            size: 10,
                            weight: FontWeight.w700,
                            color: VoltColors.emeraldDark,
                          ),
                        ),
                      ),
                    ],
                  ],
                ),
              ),
              if (subtitle != null)
                Text(
                  subtitle!,
                  maxLines: 1,
                  overflow: TextOverflow.ellipsis,
                  style: VoltTheme.body(size: 11, color: VoltColors.inkMuted),
                ),
            ],
          ),
        ),
      ],
    );
  }
}

class VoltBadge extends StatelessWidget {
  final String label;
  final Color fg;
  final Color bg;
  final Color? border;
  final IconData? icon;

  const VoltBadge({
    super.key,
    required this.label,
    required this.fg,
    required this.bg,
    this.border,
    this.icon,
  });

  @override
  Widget build(BuildContext context) {
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 9, vertical: 5),
      decoration: BoxDecoration(
        color: bg,
        borderRadius: BorderRadius.circular(10),
        border: Border.all(color: border ?? fg.withValues(alpha: 0.3)),
      ),
      child: Row(
        mainAxisSize: MainAxisSize.min,
        children: [
          if (icon != null) ...[
            Icon(icon, size: 13, color: fg),
            const SizedBox(width: 4),
          ],
          Flexible(
            child: Text(
              label,
              overflow: TextOverflow.ellipsis,
              style: VoltTheme.body(size: 11, weight: FontWeight.w700, color: fg),
            ),
          ),
        ],
      ),
    );
  }
}

class OfflineCacheBanner extends StatelessWidget {
  final DateTime cachedAt;
  final VoidCallback onRetry;

  const OfflineCacheBanner({
    super.key,
    required this.cachedAt,
    required this.onRetry,
  });

  String _formatTime(DateTime dt) {
    final hh = dt.hour.toString().padLeft(2, '0');
    final mm = dt.minute.toString().padLeft(2, '0');
    return '$hh:$mm';
  }

  @override
  Widget build(BuildContext context) {
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 10),
      decoration: BoxDecoration(
        color: VoltColors.amberSoft,
        borderRadius: BorderRadius.circular(14),
        border: Border.all(color: VoltColors.amberBorder),
      ),
      child: Row(
        children: [
          const Icon(Icons.cloud_off_rounded, color: VoltColors.amber, size: 18),
          const SizedBox(width: 10),
          Expanded(
            child: Text(
              'Offline mode · Last updated at ${_formatTime(cachedAt)}',
              style: VoltTheme.body(size: 12, weight: FontWeight.w600, color: VoltColors.amber),
            ),
          ),
          TextButton(
            onPressed: onRetry,
            style: TextButton.styleFrom(
              foregroundColor: VoltColors.amber,
              minimumSize: const Size(48, 36),
              padding: const EdgeInsets.symmetric(horizontal: 10),
            ),
            child: const Text('Retry'),
          ),
        ],
      ),
    );
  }
}

Future<bool> showConfirmDialog(
  BuildContext context, {
  required String title,
  required String message,
  String confirmLabel = 'Confirm',
  bool destructive = false,
}) async {
  final res = await showDialog<bool>(
    context: context,
    builder: (ctx) => AlertDialog(
      title: Text(title, style: VoltTheme.display(size: 18)),
      content: Text(message, style: VoltTheme.body(size: 14, color: VoltColors.inkSecondary)),
      actions: [
        TextButton(
          onPressed: () => Navigator.pop(ctx, false),
          child: const Text('Cancel'),
        ),
        FilledButton(
          style: FilledButton.styleFrom(
            backgroundColor: destructive ? VoltColors.emergencyRed : VoltColors.emerald,
            foregroundColor: Colors.white,
          ),
          onPressed: () => Navigator.pop(ctx, true),
          child: Text(confirmLabel),
        ),
      ],
    ),
  );
  return res ?? false;
}
