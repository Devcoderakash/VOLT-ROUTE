import 'package:flutter/material.dart';
import 'package:google_fonts/google_fonts.dart';

class VoltColors {
  // Exact VoltRoute website light stone + charcoal + emerald palette
  static const bg = Color(0xFFFAFAF9); // stone-50
  static const surface = Color(0xFFFFFFFF); // pure white cards
  static const surfaceElevated = Color(0xFFF5F5F4); // stone-100 inset panels
  static const border = Color(0xFFE7E5E4); // stone-200
  static const borderStrong = Color(0xFFD6D3D1); // stone-300

  static const ink = Color(0xFF1C1917); // stone-900
  static const inkSecondary = Color(0xFF57534E); // stone-600
  static const inkMuted = Color(0xFF78716C); // stone-500

  static const darkCard = Color(0xFF1C1917); // stone-900 EV Profile showcase card
  static const darkCardMuted = Color(0xFF292524); // stone-800 inside dark card
  static const darkCardBorder = Color(0xFF3F3F46);

  static const emerald = Color(0xFF059669); // emerald-600 primary logo/CTA
  static const emeraldBright = Color(0xFF047857); // emerald-700 high-contrast text/icons on white
  static const emeraldDark = Color(0xFF065F46); // emerald-800 pill text
  static const emeraldSoft = Color(0xFFECFDF5); // emerald-50
  static const emeraldBorder = Color(0xFFA7F3D0); // emerald-200

  static const hostOrange = Color(0xFFEA580C); // orange-600 host pins & badges
  static const hostOrangeSoft = Color(0xFFFFF7ED); // orange-50
  static const hostOrangeBorder = Color(0xFFFED7AA); // orange-200

  static const publicBlue = Color(0xFF2563EB); // blue-600 public pins & badges
  static const publicBlueSoft = Color(0xFFEFF6FF); // blue-50
  static const publicBlueBorder = Color(0xFFBFDBFE); // blue-200

  static const emergencyRed = Color(0xFFDC2626); // red-600 emergency
  static const emergencySoft = Color(0xFFFEF2F2); // red-50
  static const emergencyBorder = Color(0xFFFECACA); // red-200

  static const amber = Color(0xFFD97706); // amber-600 fast/rating
  static const amberSoft = Color(0xFFFFFBEB); // amber-50
  static const amberBorder = Color(0xFFFDE68A); // amber-200
}

class VoltTheme {
  static TextStyle display({
    double size = 24,
    FontWeight weight = FontWeight.w700,
    Color color = VoltColors.ink,
    double? height,
  }) {
    return GoogleFonts.outfit(
      fontSize: size,
      fontWeight: weight,
      color: color,
      height: height,
      letterSpacing: -0.35,
    );
  }

  static TextStyle body({
    double size = 14,
    FontWeight weight = FontWeight.w400,
    Color color = VoltColors.inkSecondary,
    double? height,
  }) {
    return GoogleFonts.manrope(
      fontSize: size,
      fontWeight: weight,
      color: color,
      height: height,
    );
  }

  static ThemeData build() {
    final base = ThemeData.light(useMaterial3: true);
    return base.copyWith(
      scaffoldBackgroundColor: VoltColors.bg,
      colorScheme: const ColorScheme.light(
        primary: VoltColors.emerald,
        onPrimary: Colors.white,
        secondary: VoltColors.emeraldDark,
        onSecondary: Colors.white,
        surface: VoltColors.surface,
        onSurface: VoltColors.ink,
        surfaceContainerHighest: VoltColors.surfaceElevated,
        error: VoltColors.emergencyRed,
        onError: Colors.white,
        outline: VoltColors.border,
      ),
      textTheme: GoogleFonts.manropeTextTheme(base.textTheme).apply(
        bodyColor: VoltColors.ink,
        displayColor: VoltColors.ink,
      ),
      appBarTheme: const AppBarTheme(
        backgroundColor: VoltColors.surface,
        foregroundColor: VoltColors.ink,
        elevation: 0,
        scrolledUnderElevation: 0,
        centerTitle: false,
        surfaceTintColor: Colors.transparent,
      ),
      cardTheme: CardThemeData(
        color: VoltColors.surface,
        elevation: 0,
        margin: EdgeInsets.zero,
        shape: RoundedRectangleBorder(
          borderRadius: BorderRadius.circular(18),
          side: const BorderSide(color: VoltColors.border),
        ),
      ),
      filledButtonTheme: FilledButtonThemeData(
        style: FilledButton.styleFrom(
          backgroundColor: VoltColors.emerald,
          foregroundColor: Colors.white,
          minimumSize: const Size(48, 52),
          textStyle: GoogleFonts.outfit(fontSize: 15, fontWeight: FontWeight.w700),
          shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(14)),
        ),
      ),
      outlinedButtonTheme: OutlinedButtonThemeData(
        style: OutlinedButton.styleFrom(
          foregroundColor: VoltColors.ink,
          backgroundColor: VoltColors.surface,
          minimumSize: const Size(48, 50),
          side: const BorderSide(color: VoltColors.borderStrong),
          textStyle: GoogleFonts.manrope(fontSize: 14, fontWeight: FontWeight.w600),
          shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(14)),
        ),
      ),
      textButtonTheme: TextButtonThemeData(
        style: TextButton.styleFrom(
          foregroundColor: VoltColors.emeraldBright,
          textStyle: GoogleFonts.manrope(fontSize: 13.5, fontWeight: FontWeight.w600),
        ),
      ),
      chipTheme: ChipThemeData(
        backgroundColor: VoltColors.surface,
        selectedColor: VoltColors.emeraldSoft,
        side: const BorderSide(color: VoltColors.border),
        labelStyle: GoogleFonts.manrope(fontSize: 13, fontWeight: FontWeight.w600, color: VoltColors.ink),
        shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(99)),
        padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 8),
      ),
      segmentedButtonTheme: SegmentedButtonThemeData(
        style: ButtonStyle(
          backgroundColor: WidgetStateProperty.resolveWith((states) {
            if (states.contains(WidgetState.selected)) return VoltColors.darkCard;
            return VoltColors.surface;
          }),
          foregroundColor: WidgetStateProperty.resolveWith((states) {
            if (states.contains(WidgetState.selected)) return Colors.white;
            return VoltColors.inkSecondary;
          }),
          side: WidgetStateProperty.all(const BorderSide(color: VoltColors.border)),
          shape: WidgetStateProperty.all(RoundedRectangleBorder(borderRadius: BorderRadius.circular(14))),
        ),
      ),
      navigationBarTheme: NavigationBarThemeData(
        backgroundColor: VoltColors.surface,
        indicatorColor: VoltColors.emeraldSoft,
        surfaceTintColor: Colors.transparent,
        height: 70,
        labelTextStyle: WidgetStateProperty.resolveWith((states) {
          final selected = states.contains(WidgetState.selected);
          return GoogleFonts.manrope(
            fontSize: 12,
            fontWeight: selected ? FontWeight.w700 : FontWeight.w500,
            color: selected ? VoltColors.emeraldBright : VoltColors.inkMuted,
          );
        }),
        iconTheme: WidgetStateProperty.resolveWith((states) {
          final selected = states.contains(WidgetState.selected);
          return IconThemeData(
            color: selected ? VoltColors.emeraldBright : VoltColors.inkMuted,
            size: 24,
          );
        }),
      ),
      inputDecorationTheme: InputDecorationTheme(
        filled: true,
        fillColor: VoltColors.surface,
        hintStyle: GoogleFonts.manrope(color: VoltColors.inkMuted, fontSize: 14),
        labelStyle: GoogleFonts.manrope(color: VoltColors.inkSecondary, fontSize: 14),
        contentPadding: const EdgeInsets.symmetric(horizontal: 16, vertical: 14),
        border: OutlineInputBorder(
          borderRadius: BorderRadius.circular(14),
          borderSide: const BorderSide(color: VoltColors.border),
        ),
        enabledBorder: OutlineInputBorder(
          borderRadius: BorderRadius.circular(14),
          borderSide: const BorderSide(color: VoltColors.border),
        ),
        focusedBorder: OutlineInputBorder(
          borderRadius: BorderRadius.circular(14),
          borderSide: const BorderSide(color: VoltColors.emerald, width: 1.5),
        ),
      ),
      bottomSheetTheme: const BottomSheetThemeData(
        backgroundColor: VoltColors.surface,
        surfaceTintColor: Colors.transparent,
        shape: RoundedRectangleBorder(
          borderRadius: BorderRadius.vertical(top: Radius.circular(24)),
        ),
      ),
      dialogTheme: DialogThemeData(
        backgroundColor: VoltColors.surface,
        surfaceTintColor: Colors.transparent,
        shape: RoundedRectangleBorder(
          borderRadius: BorderRadius.circular(20),
          side: const BorderSide(color: VoltColors.border),
        ),
      ),
    );
  }
}
