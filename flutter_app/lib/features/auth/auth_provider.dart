import 'package:flutter/foundation.dart';
import 'package:google_sign_in/google_sign_in.dart';

import '../../core/api/dio_client.dart';
import '../../core/api/local_cache.dart';
import '../../core/api/volt_api.dart';
import '../../core/config/app_config.dart';
import 'auth_models.dart';

enum AuthStatus { initializing, authenticated, guest, unauthenticated }

class AuthProvider extends ChangeNotifier {
  final VoltApi api;
  final LocalCache cache;

  AuthStatus _status = AuthStatus.initializing;
  bool _onboardingSeen = false;
  UserProfile? _user;
  ProfileStats? _stats;
  bool _busy = false;
  String? _error;
  bool _googleInitialized = false;

  AuthProvider({required this.api, required this.cache}) {
    api.client.onUnauthorized = _handleAutoLogout;
  }

  AuthStatus get status => _status;
  bool get onboardingSeen => _onboardingSeen;
  bool get isAuthenticated => _status == AuthStatus.authenticated && _user != null;
  bool get isGuest => _status == AuthStatus.guest;
  UserProfile? get user => _user;
  ProfileStats? get stats => _stats;
  bool get busy => _busy;
  String? get error => _error;

  void _handleAutoLogout() {
    _user = null;
    _stats = null;
    _status = AuthStatus.unauthenticated;
    _error = 'Session expired. Please sign in again.';
    cache.clearAuthScoped();
    notifyListeners();
  }

  void clearError() {
    _error = null;
    notifyListeners();
  }

  Future<void> loadLocalState() async {
    _onboardingSeen = await cache.isOnboardingSeen();
    final jwt = await api.client.readJwt();
    if (jwt == null || jwt.isEmpty) {
      _user = null;
      return;
    }
    final cachedUserRaw = await cache.loadUserJson();
    if (cachedUserRaw != null) {
      _user = UserProfile.fromJson(cachedUserRaw);
    }
  }

  Future<bool> init({Duration meTimeout = const Duration(seconds: 3)}) async {
    _status = AuthStatus.initializing;
    notifyListeners();

    await loadLocalState();
    final jwt = await api.client.readJwt();
    if (jwt == null || jwt.isEmpty) {
      _user = null;
      _status = AuthStatus.unauthenticated;
      notifyListeners();
      return false;
    }

    var verifiedOnline = false;
    final cachedUserRaw = await cache.loadUserJson();
    try {
      _user = await api.fetchAuthMe(timeout: meTimeout);
      await cache.saveUserJson(_user!.toJson());
      _status = AuthStatus.authenticated;
      verifiedOnline = true;
      _safeRefreshStats();
    } on ApiException catch (e) {
      if (e.statusCode == 401 || e.statusCode == 403) {
        await api.client.clearJwt();
        await cache.clearAuthScoped();
        _user = null;
        _status = AuthStatus.unauthenticated;
      } else if (cachedUserRaw != null) {
        // Network failure: trust cached authenticated session and continue offline
        _user = UserProfile.fromJson(cachedUserRaw);
        _status = AuthStatus.authenticated;
        _error = e.message;
      } else {
        _user = null;
        _status = AuthStatus.unauthenticated;
        _error = e.message;
      }
    } catch (_) {
      if (cachedUserRaw != null) {
        _user = UserProfile.fromJson(cachedUserRaw);
        _status = AuthStatus.authenticated;
      } else {
        _user = null;
        _status = AuthStatus.unauthenticated;
      }
    }
    notifyListeners();
    return verifiedOnline;
  }

  Future<void> completeOnboarding() async {
    _onboardingSeen = true;
    await cache.setOnboardingSeen(true);
    notifyListeners();
  }

  void continueAsGuest() {
    _error = null;
    _status = AuthStatus.guest;
    notifyListeners();
  }

  Future<bool> signInWithGoogle({
    bool? ageConfirmed18Plus,
    bool? consentAccepted,
  }) async {
    _busy = true;
    _error = null;
    notifyListeners();
    try {
      if (AppConfig.googleWebClientId.trim().isEmpty) {
        throw const ApiException(
          0,
          'Google Sign-In is not configured in this build (missing GOOGLE_WEB_CLIENT_ID). Use Email Sign-In or Guest mode.',
        );
      }
      if (!_googleInitialized) {
        await GoogleSignIn.instance.initialize(
          serverClientId: AppConfig.googleWebClientId.trim(),
        );
        _googleInitialized = true;
      }
      final account = await GoogleSignIn.instance.authenticate();
      final idToken = account.authentication.idToken;
      if (idToken == null || idToken.isEmpty) {
        throw const ApiException(401, 'Google did not return an ID token. Check your Android & Web OAuth client IDs.');
      }
      final data = await api.signInWithGoogle(
        idToken,
        ageConfirmed18Plus: ageConfirmed18Plus,
        consentAccepted: consentAccepted,
      );
      _user = UserProfile.fromJson(data['user'] as Map<String, dynamic>);
      await cache.saveUserJson(_user!.toJson());
      _status = AuthStatus.authenticated;
      await _safeRefreshStats();
      return true;
    } catch (e) {
      _error = _friendlyGoogleError(e);
      return false;
    } finally {
      _busy = false;
      notifyListeners();
    }
  }

  String? _friendlyGoogleError(Object e) {
    if (e is GoogleSignInException) {
      if (e.code == GoogleSignInExceptionCode.canceled ||
          e.code == GoogleSignInExceptionCode.interrupted) {
        return null;
      }
      if (e.code == GoogleSignInExceptionCode.clientConfigurationError ||
          e.code == GoogleSignInExceptionCode.providerConfigurationError) {
        return 'Google Sign-In setup mismatch on this device (${e.code.name}). Verify Android OAuth SHA-1 & Web Client ID, or use Email Sign-In below.';
      }
      final desc = (e.description ?? '').trim();
      return desc.isNotEmpty
          ? 'Google Sign-In failed: $desc'
          : 'Google Sign-In failed (${e.code.name}). Try Email Sign-In below.';
    }
    if (e is ApiException) {
      if (e.statusCode == 404 || e.statusCode == 405) {
        return 'Backend auth service unavailable (HTTP ${e.statusCode}). Check API deployment or use Email Sign-In.';
      }
      return e.message;
    }
    return e.toString();
  }

  Future<bool> loginWithEmail({
    required String email,
    required String password,
  }) async {
    _busy = true;
    _error = null;
    notifyListeners();
    try {
      final data = await api.loginWithEmail(email: email.trim(), password: password);
      _user = UserProfile.fromJson(data['user'] as Map<String, dynamic>);
      await cache.saveUserJson(_user!.toJson());
      _status = AuthStatus.authenticated;
      await _safeRefreshStats();
      return true;
    } catch (e) {
      _error = e.toString();
      return false;
    } finally {
      _busy = false;
      notifyListeners();
    }
  }

  Future<bool> registerWithEmail({
    required String name,
    required String email,
    required String password,
    String? phone,
    bool ageConfirmed18Plus = true,
    bool consentAccepted = true,
  }) async {
    _busy = true;
    _error = null;
    notifyListeners();
    try {
      final data = await api.registerWithEmail(
        name: name.trim(),
        email: email.trim(),
        password: password,
        phone: phone,
        ageConfirmed18Plus: ageConfirmed18Plus,
        consentAccepted: consentAccepted,
      );
      _user = UserProfile.fromJson(data['user'] as Map<String, dynamic>);
      await cache.saveUserJson(_user!.toJson());
      _status = AuthStatus.authenticated;
      await _safeRefreshStats();
      return true;
    } catch (e) {
      _error = e.toString();
      return false;
    } finally {
      _busy = false;
      notifyListeners();
    }
  }

  Future<String> forgotPassword(String email) async {
    return api.forgotPassword(email.trim());
  }

  Future<void> refreshProfile() async {
    if (!isAuthenticated) return;
    try {
      _user = await api.fetchProfile();
      await cache.saveUserJson(_user!.toJson());
      await _safeRefreshStats();
      notifyListeners();
    } catch (_) {}
  }

  Future<void> _safeRefreshStats() async {
    try {
      _stats = await api.fetchProfileStats();
      notifyListeners();
    } catch (_) {}
  }

  Future<void> updateProfile(Map<String, dynamic> patch) async {
    _user = await api.updateProfile(patch);
    await cache.saveUserJson(_user!.toJson());
    notifyListeners();
  }

  Future<void> logout() async {
    _busy = true;
    notifyListeners();
    await api.logout();
    try {
      if (_googleInitialized) {
        await GoogleSignIn.instance.signOut();
      }
    } catch (_) {}
    await cache.clearAuthScoped();
    _user = null;
    _stats = null;
    _error = null;
    _status = AuthStatus.unauthenticated;
    _busy = false;
    notifyListeners();
  }

  Future<void> deleteAccount() async {
    _busy = true;
    notifyListeners();
    try {
      await api.deleteProfileAccount();
      await cache.clearAuthScoped();
      _user = null;
      _stats = null;
      _error = null;
      _status = AuthStatus.unauthenticated;
    } finally {
      _busy = false;
      notifyListeners();
    }
  }
}
