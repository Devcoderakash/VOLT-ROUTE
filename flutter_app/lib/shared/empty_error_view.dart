import 'package:flutter/material.dart';

import '../core/theme/volt_theme.dart';

class EmptyErrorView extends StatelessWidget {
  final IconData icon;
  final String title;
  final String subtitle;
  final String? actionLabel;
  final VoidCallback? onAction;
  final bool isError;

  const EmptyErrorView({
    super.key,
    required this.icon,
    required this.title,
    required this.subtitle,
    this.actionLabel,
    this.onAction,
    this.isError = false,
  });

  @override
  Widget build(BuildContext context) {
    final accent = isError ? VoltColors.emergencyRed : VoltColors.emerald;
    final softBg = isError ? VoltColors.emergencySoft : VoltColors.emeraldSoft;

    return Container(
      width: double.infinity,
      padding: const EdgeInsets.all(24),
      decoration: BoxDecoration(
        color: VoltColors.surface,
        borderRadius: BorderRadius.circular(18),
        border: Border.all(
          color: isError ? VoltColors.emergencyBorder : VoltColors.border,
        ),
      ),
      child: Column(
        mainAxisSize: MainAxisSize.min,
        children: [
          Container(
            width: 56,
            height: 56,
            decoration: BoxDecoration(color: softBg, shape: BoxShape.circle),
            child: Icon(icon, color: accent, size: 28),
          ),
          const SizedBox(height: 14),
          Text(
            title,
            textAlign: TextAlign.center,
            style: VoltTheme.display(size: 18),
          ),
          const SizedBox(height: 6),
          Text(
            subtitle,
            textAlign: TextAlign.center,
            style: VoltTheme.body(size: 13, color: VoltColors.inkSecondary, height: 1.45),
          ),
          if (actionLabel != null && onAction != null) ...[
            const SizedBox(height: 16),
            FilledButton.icon(
              onPressed: onAction,
              icon: Icon(isError ? Icons.refresh_rounded : Icons.bolt_rounded),
              label: Text(actionLabel!),
            ),
          ],
        ],
      ),
    );
  }
}
