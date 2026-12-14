import 'package:flutter/material.dart';
import 'package:flutter_native_splash/flutter_native_splash.dart';
import 'package:provider/provider.dart';

import 'core/api/dio_client.dart';
import 'core/api/local_cache.dart';
import 'core/api/volt_api.dart';
import 'core/theme/volt_theme.dart';
import 'shared/volt_widgets.dart';
import 'features/auth/auth_provider.dart';
import 'features/auth/login_screen.dart';
import 'features/auth/onboarding_screen.dart';
import 'features/booking/booking_provider.dart';
import 'features/booking/booking_sheet.dart';
import 'features/booking/bookings_screen.dart';
import 'features/profile/profile_screen.dart';
import 'features/session/live_session_provider.dart';
import 'features/session/live_session_screen.dart';
import 'features/splash/splash_screen.dart';
import 'features/wallet/wallet_provider.dart';
import 'features/stations/home_screen.dart';
import 'features/stations/map_screen.dart';
import 'features/stations/station_model.dart';
import 'features/stations/station_provider.dart';
import 'features/vehicle/vehicle_provider.dart';
import 'features/vehicle/vehicle_setup_screen.dart';

void main() {
  final binding = WidgetsFlutterBinding.ensureInitialized();
  FlutterNativeSplash.preserve(widgetsBinding: binding);
  runApp(const VoltRouteApp());
}

class VoltRouteApp extends StatefulWidget {
  final VoltApi? overrideApi;
  final LocalCache? overrideCache;
  final AuthProvider? overrideAuth;
  final VehicleProvider? overrideVehicle;
  final WalletProvider? overrideWallet;
  final LiveSessionProvider? overrideSession;
  final Future<SplashDestination> Function()? overrideResolveSplash;
  final bool skipInitialNetworkSync;
  final Duration splashAnimationDuration;
  final Duration splashMaxTimeout;

  const VoltRouteApp({
    super.key,
    this.overrideApi,
    this.overrideCache,
    this.overrideAuth,
    this.overrideVehicle,
    this.overrideWallet,
    this.overrideSession,
    this.overrideResolveSplash,
    this.skipInitialNetworkSync = false,
    this.splashAnimationDuration = const Duration(milliseconds: 2200),
    this.splashMaxTimeout = const Duration(seconds: 6),
  });

  @override
  State<VoltRouteApp> createState() => _VoltRouteAppState();
}

class _VoltRouteAppState extends State<VoltRouteApp> {
  late final LocalCache _cache;
  late final VoltApi _api;
  late final AuthProvider _auth;
  late final VehicleProvider _vehicle;
  late final StationProvider _stations;
  late final BookingProvider _bookings;
  late final WalletProvider _wallet;
  late final LiveSessionProvider _liveSession;
  bool _vehicleSetupSkippedThisSession = false;
  bool _forceVehicleConnectAfterAuth = false;

  @override
  void initState() {
    super.initState();
    _cache = widget.overrideCache ?? LocalCache();
    _api = widget.overrideApi ?? VoltApi(DioClient());
    _auth = widget.overrideAuth ?? AuthProvider(api: _api, cache: _cache);
    _vehicle = widget.overrideVehicle ?? VehicleProvider(api: _api, cache: _cache);
    _stations = StationProvider(api: _api, cache: _cache);
    _bookings = BookingProvider(api: _api);
    _wallet = widget.overrideWallet ?? WalletProvider(api: _api);
    _liveSession = widget.overrideSession ?? LiveSessionProvider(api: _api, walletProvider: _wallet);

    // Refresh recommendations automatically whenever live OBD SoC changes by >=2%
    _vehicle.onSignificantSocChange = () {
      _stations.refresh(_vehicle);
    };
  }

  Future<SplashDestination> _resolveStartup() async {
    await _vehicle.initLocal();
    await _auth.loadLocalState();
    if (widget.overrideResolveSplash != null) {
      return widget.overrideResolveSplash!();
    }

    final verifiedOnline = await _auth.init(meTimeout: const Duration(seconds: 3));

    if (verifiedOnline && _auth.isAuthenticated && !widget.skipInitialNetworkSync) {
      await _vehicle.syncFromBackend(timeout: const Duration(seconds: 3));
      _bookings.syncBookings(silent: true);
      _wallet.syncWallet(silent: true);
      _liveSession.restoreActiveSession();
    }
    if (!widget.skipInitialNetworkSync && _auth.isAuthenticated && _vehicle.hasConfiguredVehicle) {
      _stations.ensureInitialLocationAndRefresh(_vehicle);
    }

    return _bestKnownDestination();
  }

  SplashDestination _bestKnownDestination() {
    if (!_auth.onboardingSeen) return SplashDestination.onboarding;
    if (!_auth.isAuthenticated) return SplashDestination.login;
    if (_vehicle.hasConfiguredVehicle) return SplashDestination.home;
    return SplashDestination.addVehicle;
  }

  void _syncAfterAuthSuccess() {
    setState(() {
      _vehicleSetupSkippedThisSession = false;
      _forceVehicleConnectAfterAuth = true;
    });
    if (widget.skipInitialNetworkSync) return;
    Future(() async {
      await _vehicle.syncFromBackend(timeout: const Duration(seconds: 3));
      await _bookings.syncBookings(silent: true);
      await _wallet.syncWallet(silent: true);
      await _liveSession.restoreActiveSession();
    });
  }

  @override
  void dispose() {
    if (widget.overrideAuth == null) _auth.dispose();
    if (widget.overrideVehicle == null) _vehicle.dispose();
    if (widget.overrideWallet == null) _wallet.dispose();
    if (widget.overrideSession == null) _liveSession.dispose();
    _stations.dispose();
    _bookings.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    return MultiProvider(
      providers: [
        ChangeNotifierProvider.value(value: _auth),
        ChangeNotifierProvider.value(value: _vehicle),
        ChangeNotifierProvider.value(value: _stations),
        ChangeNotifierProvider.value(value: _bookings),
        ChangeNotifierProvider.value(value: _wallet),
        ChangeNotifierProvider.value(value: _liveSession),
      ],
      child: MaterialApp(
        title: 'VoltRoute',
        debugShowCheckedModeBanner: false,
        theme: VoltTheme.build(),
        home: SplashScreen(
          resolveRoute: _resolveStartup,
          fallbackRoute: _bestKnownDestination,
          animationDuration: widget.splashAnimationDuration,
          maxTimeout: widget.splashMaxTimeout,
          onFirstFrame: () {
            try {
              FlutterNativeSplash.remove();
            } catch (_) {}
          },
          buildNextScreen: (dest) => _VoltRootRouter(
            initialDestination: dest,
            vehicleSetupSkipped: _vehicleSetupSkippedThisSession,
            forceVehicleConnect: _forceVehicleConnectAfterAuth,
            onSkipVehicleSetup: () => setState(() {
              _vehicleSetupSkippedThisSession = true;
              _forceVehicleConnectAfterAuth = false;
            }),
            onAuthSuccess: _syncAfterAuthSuccess,
            onRefreshStations: () {
              if (!widget.skipInitialNetworkSync) {
                _stations.ensureInitialLocationAndRefresh(_vehicle);
              }
            },
          ),
        ),
      ),
    );
  }
}

class _VoltRootRouter extends StatefulWidget {
  final SplashDestination initialDestination;
  final bool vehicleSetupSkipped;
  final bool forceVehicleConnect;
  final VoidCallback onSkipVehicleSetup;
  final VoidCallback onAuthSuccess;
  final VoidCallback onRefreshStations;

  const _VoltRootRouter({
    required this.initialDestination,
    required this.vehicleSetupSkipped,
    required this.forceVehicleConnect,
    required this.onSkipVehicleSetup,
    required this.onAuthSuccess,
    required this.onRefreshStations,
  });

  @override
  State<_VoltRootRouter> createState() => _VoltRootRouterState();
}

class _VoltRootRouterState extends State<_VoltRootRouter> {
  late bool _skippedVehicle = widget.vehicleSetupSkipped;
  bool _guestInitialized = false;

  @override
  Widget build(BuildContext context) {
    return Consumer2<AuthProvider, VehicleProvider>(
      builder: (context, auth, vehicle, _) {
        if (auth.status == AuthStatus.initializing) {
          switch (widget.initialDestination) {
            case SplashDestination.onboarding:
              return const OnboardingScreen();
            case SplashDestination.home:
              return const DriverShell();
            case SplashDestination.addVehicle:
              return VehicleSetupScreen(
                isPostLoginFlow: true,
                onCompleted: () {
                  setState(() => _skippedVehicle = true);
                  widget.onSkipVehicleSetup();
                  widget.onRefreshStations();
                },
              );
            case SplashDestination.login:
              return LoginScreen(onAuthSuccess: widget.onAuthSuccess);
          }
        }

        if (!auth.onboardingSeen) {
          return const OnboardingScreen();
        }
        if (auth.status == AuthStatus.unauthenticated) {
          return LoginScreen(onAuthSuccess: widget.onAuthSuccess);
        }
        if (auth.isAuthenticated &&
            (widget.forceVehicleConnect || (!vehicle.hasConfiguredVehicle && !_skippedVehicle))) {
          return VehicleSetupScreen(
            isPostLoginFlow: true,
            onCompleted: () {
              setState(() => _skippedVehicle = true);
              widget.onSkipVehicleSetup();
              widget.onRefreshStations();
            },
          );
        }
        if (!_guestInitialized) {
          _guestInitialized = true;
          WidgetsBinding.instance.addPostFrameCallback((_) {
            if (mounted) widget.onRefreshStations();
          });
        }
        return const DriverShell();
      },
    );
  }
}

class DriverShell extends StatefulWidget {
  const DriverShell({super.key});

  @override
  State<DriverShell> createState() => _DriverShellState();
}

class _DriverShellState extends State<DriverShell> {
  int _tabIndex = 0;

  Future<bool> _ensureSignedIn(String promptTitle) async {
    final auth = context.read<AuthProvider>();
    if (auth.isAuthenticated) return true;

    bool loggedIn = false;
    await Navigator.push<void>(
      context,
      MaterialPageRoute(
        fullscreenDialog: true,
        builder: (ctx) => LoginScreen(
          promptTitle: promptTitle,
          showGuestOption: false,
          onAuthSuccess: () {
            loggedIn = true;
            Navigator.pop(ctx);
          },
        ),
      ),
    );
    if (loggedIn && mounted) {
      await context.read<VehicleProvider>().syncFromBackend(timeout: const Duration(seconds: 3));
      if (mounted) await context.read<BookingProvider>().syncBookings();
    }
    return loggedIn;
  }

  Future<void> _startBooking(StationModel station) async {
    final ok = await _ensureSignedIn('Sign in to reserve bays, receive host replies & pay by UPI');
    if (!ok || !mounted) return;
    await showModalBottomSheet<void>(
      context: context,
      isScrollControlled: true,
      useSafeArea: true,
      builder: (_) => BookingSheet(
        station: station,
        onBookedNavigate: () {
          setState(() => _tabIndex = 2);
        },
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    final activeCount = context.watch<BookingProvider>().activeBookings.length;
    final width = MediaQuery.sizeOf(context).width;
    final isWide = width >= 720;

    Widget wrapCentered(Widget child) {
      if (!isWide) return child;
      return Center(
        child: ConstrainedBox(
          constraints: const BoxConstraints(maxWidth: 760),
          child: child,
        ),
      );
    }

    final bodyStack = IndexedStack(
      index: _tabIndex,
      children: [
        wrapCentered(HomeScreen(onBookStation: _startBooking)),
        _tabIndex == 1
            ? MapScreen(onBookStation: _startBooking)
            : const SizedBox.shrink(),
        wrapCentered(
          BookingsScreen(
            onRequireSignIn: () => _ensureSignedIn('Sign in to view your bookings & pay via UPI'),
          ),
        ),
        wrapCentered(
          ProfileScreen(
            onRequireSignIn: () => _ensureSignedIn('Sign in to manage your EV garage & stats'),
          ),
        ),
      ],
    );

    return Scaffold(
      appBar: AppBar(
        title: const VoltBrandLogo(size: 34, showPill: true),
        actions: [
          Consumer<LiveSessionProvider>(
            builder: (ctx, lsp, _) {
              if (!lsp.hasActiveCharging) return const SizedBox.shrink();
              return Padding(
                padding: const EdgeInsets.only(right: 10),
                child: ActionChip(
                  avatar: const Icon(Icons.bolt_rounded, size: 16, color: VoltColors.emeraldBright),
                  backgroundColor: VoltColors.emeraldSoft,
                  side: const BorderSide(color: VoltColors.emeraldBorder),
                  label: Text(
                    '₹${(lsp.animatedBalancePaise / 100.0).toStringAsFixed(2)} Live',
                    style: VoltTheme.body(size: 12, weight: FontWeight.w700, color: VoltColors.emeraldDark),
                  ),
                  onPressed: () => Navigator.push(
                    ctx,
                    MaterialPageRoute(builder: (_) => const LiveSessionScreen()),
                  ),
                ),
              );
            },
          ),
        ],
        bottom: const PreferredSize(
          preferredSize: Size.fromHeight(1),
          child: Divider(height: 1, color: VoltColors.border),
        ),
      ),
      body: isWide
          ? Row(
              children: [
                NavigationRail(
                  selectedIndex: _tabIndex,
                  onDestinationSelected: (idx) => setState(() => _tabIndex = idx),
                  extended: width >= 980,
                  backgroundColor: VoltColors.surface,
                  indicatorColor: VoltColors.emeraldSoft,
                  selectedIconTheme: const IconThemeData(color: VoltColors.emeraldBright),
                  selectedLabelTextStyle: VoltTheme.body(
                    size: 13,
                    weight: FontWeight.w700,
                    color: VoltColors.emeraldDark,
                  ),
                  destinations: [
                    const NavigationRailDestination(
                      icon: Icon(Icons.home_outlined),
                      selectedIcon: Icon(Icons.home_rounded),
                      label: Text('Home'),
                    ),
                    const NavigationRailDestination(
                      icon: Icon(Icons.map_outlined),
                      selectedIcon: Icon(Icons.map_rounded),
                      label: Text('Map'),
                    ),
                    NavigationRailDestination(
                      icon: Badge(
                        isLabelVisible: activeCount > 0,
                        label: Text('$activeCount'),
                        child: const Icon(Icons.receipt_long_outlined),
                      ),
                      selectedIcon: Badge(
                        isLabelVisible: activeCount > 0,
                        label: Text('$activeCount'),
                        child: const Icon(Icons.receipt_long_rounded),
                      ),
                      label: const Text('Bookings'),
                    ),
                    const NavigationRailDestination(
                      icon: Icon(Icons.person_outline_rounded),
                      selectedIcon: Icon(Icons.person_rounded),
                      label: Text('Profile'),
                    ),
                  ],
                ),
                const VerticalDivider(width: 1, color: VoltColors.border),
                Expanded(child: bodyStack),
              ],
            )
          : bodyStack,
      bottomNavigationBar: isWide
          ? null
          : NavigationBar(
              selectedIndex: _tabIndex,
              onDestinationSelected: (idx) => setState(() => _tabIndex = idx),
              destinations: [
                const NavigationDestination(
                  icon: Icon(Icons.home_outlined),
                  selectedIcon: Icon(Icons.home_rounded),
                  label: 'Home',
                ),
                const NavigationDestination(
                  icon: Icon(Icons.map_outlined),
                  selectedIcon: Icon(Icons.map_rounded),
                  label: 'Map',
                ),
                NavigationDestination(
                  icon: Badge(
                    isLabelVisible: activeCount > 0,
                    label: Text('$activeCount'),
                    child: const Icon(Icons.receipt_long_outlined),
                  ),
                  selectedIcon: Badge(
                    isLabelVisible: activeCount > 0,
                    label: Text('$activeCount'),
                    child: const Icon(Icons.receipt_long_rounded),
                  ),
                  label: 'Bookings',
                ),
                const NavigationDestination(
                  icon: Icon(Icons.person_outline_rounded),
                  selectedIcon: Icon(Icons.person_rounded),
                  label: 'Profile',
                ),
              ],
            ),
    );
  }
}
