import 'package:flutter/material.dart';

import '../core/theme/volt_theme.dart';

class StationCardSkeletonList extends StatelessWidget {
  final int count;

  const StationCardSkeletonList({super.key, this.count = 3});

  @override
  Widget build(BuildContext context) {
    return Column(
      children: List.generate(
        count,
        (index) => Container(
          margin: const EdgeInsets.only(bottom: 12),
          padding: const EdgeInsets.all(16),
          decoration: BoxDecoration(
            color: VoltColors.surface,
            borderRadius: BorderRadius.circular(18),
            border: Border.all(color: VoltColors.border),
          ),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Row(
                children: [
                  _SkeletonBox(width: 72, height: 22),
                  const SizedBox(width: 8),
                  _SkeletonBox(width: 86, height: 22),
                  const Spacer(),
                  _SkeletonBox(width: 56, height: 22),
                ],
              ),
              const SizedBox(height: 12),
              _SkeletonBox(width: 210, height: 18),
              const SizedBox(height: 8),
              _SkeletonBox(width: 150, height: 14),
              const SizedBox(height: 14),
              Row(
                children: [
                  Expanded(child: _SkeletonBox(width: double.infinity, height: 42)),
                  const SizedBox(width: 10),
                  Expanded(child: _SkeletonBox(width: double.infinity, height: 42)),
                ],
              ),
            ],
          ),
        ),
      ),
    );
  }
}

class _SkeletonBox extends StatelessWidget {
  final double width;
  final double height;

  const _SkeletonBox({required this.width, required this.height});

  @override
  Widget build(BuildContext context) {
    return Container(
      width: width,
      height: height,
      decoration: BoxDecoration(
        color: VoltColors.surfaceElevated,
        borderRadius: BorderRadius.circular(10),
      ),
    );
  }
}
