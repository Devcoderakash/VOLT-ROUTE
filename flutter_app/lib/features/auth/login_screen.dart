import 'package:flutter/material.dart';
import 'package:provider/provider.dart';

import '../../core/theme/volt_theme.dart';
import '../../shared/legal_sheet.dart';
import '../../shared/volt_widgets.dart';
import 'auth_provider.dart';

class LoginScreen extends StatefulWidget {
  final VoidCallback? onAuthSuccess;
  final String? promptTitle;
  final bool showGuestOption;

  const LoginScreen({
    super.key,
    this.onAuthSuccess,
    this.promptTitle,
    this.showGuestOption = true,
  });

  @override
  State<LoginScreen> createState() => _LoginScreenState();
}

class _LoginScreenState extends State<LoginScreen> {
  final _formKey = GlobalKey<FormState>();
  final _nameCtrl = TextEditingController();
  final _emailCtrl = TextEditingController();
  final _passCtrl = TextEditingController();
  final _phoneCtrl = TextEditingController();

  bool _isSignUp = false;
  bool _obscure = true;
  bool _age18Confirmed = false;
  bool _dpdpConsent = false;

  @override
  void dispose() {
    _nameCtrl.dispose();
    _emailCtrl.dispose();
    _passCtrl.dispose();
    _phoneCtrl.dispose();
    super.dispose();
  }

  Future<void> _submitEmail(AuthProvider auth) async {
    if (!(_formKey.currentState?.validate() ?? false)) return;
    if (_isSignUp && (!_age18Confirmed || !_dpdpConsent)) {
      ScaffoldMessenger.of(context).showSnackBar(
        const SnackBar(
          content: Text('Please confirm you are 18+ and accept the Privacy Consent to register.'),
        ),
      );
      return;
    }
    final ok = _isSignUp
        ? await auth.registerWithEmail(
            name: _nameCtrl.text,
            email: _emailCtrl.text,
            password: _passCtrl.text,
            phone: _phoneCtrl.text,
            ageConfirmed18Plus: _age18Confirmed,
            consentAccepted: _dpdpConsent,
          )
        : await auth.loginWithEmail(
            email: _emailCtrl.text,
            password: _passCtrl.text,
          );
    if (ok && mounted) {
      widget.onAuthSuccess?.call();
    }
  }

  Future<void> _googleSignIn(AuthProvider auth) async {
    final ok = await auth.signInWithGoogle(
      ageConfirmed18Plus: _age18Confirmed ? true : null,
      consentAccepted: _dpdpConsent ? true : null,
    );
    if (ok && mounted) {
      widget.onAuthSuccess?.call();
    }
  }

  Future<void> _showForgotPasswordDialog(AuthProvider auth) async {
    final ctrl = TextEditingController(text: _emailCtrl.text.trim());
    String? resultMsg;
    await showDialog<void>(
      context: context,
      builder: (ctx) => StatefulBuilder(
        builder: (ctx, setDialogState) => AlertDialog(
          title: Text('Reset Password', style: VoltTheme.display(size: 18)),
          content: Column(
            mainAxisSize: MainAxisSize.min,
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              TextField(
                controller: ctrl,
                keyboardType: TextInputType.emailAddress,
                decoration: const InputDecoration(
                  labelText: 'Registered email',
                  hintText: 'driver@example.com',
                ),
              ),
              if (resultMsg != null) ...[
                const SizedBox(height: 12),
                Container(
                  padding: const EdgeInsets.all(10),
                  decoration: BoxDecoration(
                    color: VoltColors.amberSoft,
                    borderRadius: BorderRadius.circular(10),
                    border: Border.all(color: VoltColors.amberBorder),
                  ),
                  child: Text(
                    resultMsg!,
                    style: VoltTheme.body(size: 12.5, color: VoltColors.amber),
                  ),
                ),
              ],
            ],
          ),
          actions: [
            TextButton(onPressed: () => Navigator.pop(ctx), child: const Text('Close')),
            FilledButton(
              onPressed: () async {
                final email = ctrl.text.trim();
                if (!email.contains('@')) {
                  setDialogState(() => resultMsg = 'Enter a valid email address.');
                  return;
                }
                try {
                  final msg = await auth.forgotPassword(email);
                  setDialogState(() => resultMsg = msg);
                } catch (e) {
                  setDialogState(() => resultMsg = e.toString());
                }
              },
              child: const Text('Request reset'),
            ),
          ],
        ),
      ),
    );
    ctrl.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final auth = context.watch<AuthProvider>();

    return Scaffold(
      backgroundColor: VoltColors.bg,
      body: SafeArea(
        child: SingleChildScrollView(
          padding: const EdgeInsets.fromLTRB(20, 20, 20, 28),
          child: Center(
            child: ConstrainedBox(
              constraints: const BoxConstraints(maxWidth: 520),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.stretch,
                children: [
              const VoltBrandLogo(
                size: 42,
                showPill: true,
                subtitle: 'Smart EV Charging · India',
              ),
              const SizedBox(height: 20),

              Container(
                padding: const EdgeInsets.all(20),
                decoration: BoxDecoration(
                  color: VoltColors.surface,
                  borderRadius: BorderRadius.circular(24),
                  border: Border.all(color: VoltColors.border),
                  boxShadow: const [
                    BoxShadow(
                      color: Color(0x0A1C1917),
                      blurRadius: 20,
                      offset: Offset(0, 6),
                    ),
                  ],
                ),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.stretch,
                  children: [
                    Text(
                      _isSignUp ? 'Create your EV account' : 'Sign in to VoltRoute',
                      style: VoltTheme.display(size: 22),
                    ),
                    const SizedBox(height: 4),
                    Text(
                      widget.promptTitle ??
                          'Connect your EV after sign-in to get real stations, range routing & UPI payments.',
                      style: VoltTheme.body(size: 13, color: VoltColors.inkSecondary, height: 1.4),
                    ),
                    const SizedBox(height: 18),

                    // Continue with Google (Website SignInModal style primary button)
                    OutlinedButton(
                      onPressed: auth.busy ? null : () => _googleSignIn(auth),
                      style: OutlinedButton.styleFrom(
                        minimumSize: const Size.fromHeight(52),
                        backgroundColor: VoltColors.surface,
                        side: const BorderSide(color: VoltColors.borderStrong),
                        shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(14)),
                      ),
                      child: Row(
                        mainAxisAlignment: MainAxisAlignment.center,
                        children: [
                          Container(
                            width: 24,
                            height: 24,
                            alignment: Alignment.center,
                            decoration: BoxDecoration(
                              color: VoltColors.emeraldSoft,
                              borderRadius: BorderRadius.circular(6),
                            ),
                            child: Text(
                              'G',
                              style: VoltTheme.display(size: 15, color: VoltColors.emerald),
                            ),
                          ),
                          const SizedBox(width: 10),
                          Flexible(
                            child: Text(
                              'Continue with Google',
                              maxLines: 1,
                              overflow: TextOverflow.ellipsis,
                              style: VoltTheme.body(
                                size: 14.5,
                                weight: FontWeight.w700,
                                color: VoltColors.ink,
                              ),
                            ),
                          ),
                        ],
                      ),
                    ),
                    const SizedBox(height: 16),

                    Row(
                      children: [
                        const Expanded(child: Divider(color: VoltColors.border)),
                        Padding(
                          padding: const EdgeInsets.symmetric(horizontal: 12),
                          child: Text(
                            'OR WITH EMAIL',
                            style: VoltTheme.body(
                              size: 10.5,
                              weight: FontWeight.w700,
                              color: VoltColors.inkMuted,
                            ),
                          ),
                        ),
                        const Expanded(child: Divider(color: VoltColors.border)),
                      ],
                    ),
                    const SizedBox(height: 16),

                    // Sign In / Sign Up Switcher matching website dark active pill
                    Container(
                      padding: const EdgeInsets.all(4),
                      decoration: BoxDecoration(
                        color: VoltColors.surfaceElevated,
                        borderRadius: BorderRadius.circular(14),
                        border: Border.all(color: VoltColors.border),
                      ),
                      child: Row(
                        children: [
                          Expanded(
                            child: _TabPill(
                              label: 'Sign In',
                              selected: !_isSignUp,
                              onTap: () => setState(() => _isSignUp = false),
                            ),
                          ),
                          Expanded(
                            child: _TabPill(
                              label: 'Create Account',
                              selected: _isSignUp,
                              onTap: () => setState(() => _isSignUp = true),
                            ),
                          ),
                        ],
                      ),
                    ),
                    const SizedBox(height: 16),

                    if (auth.error != null) ...[
                      Container(
                        padding: const EdgeInsets.all(12),
                        margin: const EdgeInsets.only(bottom: 14),
                        decoration: BoxDecoration(
                          color: VoltColors.emergencySoft,
                          borderRadius: BorderRadius.circular(12),
                          border: Border.all(color: VoltColors.emergencyBorder),
                        ),
                        child: Row(
                          children: [
                            const Icon(Icons.error_outline,
                                color: VoltColors.emergencyRed, size: 18),
                            const SizedBox(width: 8),
                            Expanded(
                              child: Text(
                                auth.error!,
                                style: VoltTheme.body(
                                  size: 12.5,
                                  weight: FontWeight.w600,
                                  color: VoltColors.emergencyRed,
                                ),
                              ),
                            ),
                          ],
                        ),
                      ),
                    ],

                    Form(
                      key: _formKey,
                      child: Column(
                        children: [
                          if (_isSignUp) ...[
                            TextFormField(
                              controller: _nameCtrl,
                              textInputAction: TextInputAction.next,
                              decoration: const InputDecoration(
                                labelText: 'Full Name',
                                prefixIcon: Icon(Icons.person_outline_rounded),
                              ),
                              validator: (v) =>
                                  (v == null || v.trim().length < 2) ? 'Enter your full name' : null,
                            ),
                            const SizedBox(height: 12),
                          ],
                          TextFormField(
                            controller: _emailCtrl,
                            keyboardType: TextInputType.emailAddress,
                            textInputAction: TextInputAction.next,
                            decoration: const InputDecoration(
                              labelText: 'Email Address',
                              prefixIcon: Icon(Icons.mail_outline_rounded),
                            ),
                            validator: (v) {
                              final val = (v ?? '').trim();
                              if (!val.contains('@') || !val.contains('.')) {
                                return 'Enter a valid email address';
                              }
                              return null;
                            },
                          ),
                          const SizedBox(height: 12),
                          TextFormField(
                            controller: _passCtrl,
                            obscureText: _obscure,
                            textInputAction:
                                _isSignUp ? TextInputAction.next : TextInputAction.done,
                            decoration: InputDecoration(
                              labelText: 'Password',
                              prefixIcon: const Icon(Icons.lock_outline_rounded),
                              suffixIcon: IconButton(
                                onPressed: () => setState(() => _obscure = !_obscure),
                                icon: Icon(
                                  _obscure
                                      ? Icons.visibility_outlined
                                      : Icons.visibility_off_outlined,
                                ),
                              ),
                            ),
                            validator: (v) {
                              if (v == null || v.length < (_isSignUp ? 8 : 1)) {
                                return _isSignUp
                                    ? 'Minimum 8 characters required'
                                    : 'Enter your password';
                              }
                              return null;
                            },
                          ),
                          if (_isSignUp) ...[
                            const SizedBox(height: 12),
                            TextFormField(
                              controller: _phoneCtrl,
                              keyboardType: TextInputType.phone,
                              decoration: const InputDecoration(
                                labelText: 'Mobile Number (optional for bookings)',
                                prefixIcon: Icon(Icons.phone_outlined),
                              ),
                            ),
                            const SizedBox(height: 10),
                            CheckboxListTile(
                              contentPadding: EdgeInsets.zero,
                              dense: true,
                              controlAffinity: ListTileControlAffinity.leading,
                              value: _age18Confirmed,
                              onChanged: (v) => setState(() => _age18Confirmed = v ?? false),
                              title: Text(
                                'I confirm I am 18 years or older',
                                style: VoltTheme.body(size: 12.5, color: VoltColors.ink),
                              ),
                            ),
                            CheckboxListTile(
                              contentPadding: EdgeInsets.zero,
                              dense: true,
                              controlAffinity: ListTileControlAffinity.leading,
                              value: _dpdpConsent,
                              onChanged: (v) => setState(() => _dpdpConsent = v ?? false),
                              title: Text(
                                'I consent to VoltRoute processing my name, email, GPS & phone per the Privacy Policy (withdraw anytime).',
                                style: VoltTheme.body(size: 12, color: VoltColors.inkSecondary),
                              ),
                            ),
                          ],
                        ],
                      ),
                    ),

                    if (!_isSignUp)
                      Align(
                        alignment: Alignment.centerRight,
                        child: TextButton(
                          onPressed: auth.busy ? null : () => _showForgotPasswordDialog(auth),
                          child: const Text('Forgot password?'),
                        ),
                      )
                    else
                      const SizedBox(height: 16),

                    FilledButton(
                      onPressed: auth.busy ? null : () => _submitEmail(auth),
                      child: auth.busy
                          ? const SizedBox(
                              width: 22,
                              height: 22,
                              child: CircularProgressIndicator(
                                strokeWidth: 2.2,
                                color: Colors.white,
                              ),
                            )
                          : Text(_isSignUp ? 'Create Driver Account' : 'Sign In'),
                    ),

                    if (widget.showGuestOption) ...[
                      const SizedBox(height: 10),
                      TextButton(
                        onPressed: auth.busy ? null : auth.continueAsGuest,
                        child: Text(
                          'Continue as guest',
                          style: VoltTheme.body(
                            size: 13,
                            weight: FontWeight.w600,
                            color: VoltColors.inkSecondary,
                          ),
                        ),
                      ),
                    ],
                  ],
                ),
              ),

              const SizedBox(height: 14),
              Row(
                mainAxisAlignment: MainAxisAlignment.center,
                children: [
                  const Icon(Icons.verified_user_outlined,
                      size: 15, color: VoltColors.emeraldBright),
                  const SizedBox(width: 6),
                  Flexible(
                    child: Text(
                      'Basic profile scopes only (openid, email, profile)',
                      maxLines: 1,
                      overflow: TextOverflow.ellipsis,
                      style: VoltTheme.body(size: 11.5, color: VoltColors.inkMuted),
                    ),
                  ),
                ],
              ),
              const SizedBox(height: 4),
              Wrap(
                alignment: WrapAlignment.center,
                spacing: 8,
                runSpacing: 4,
                children: [
                  TextButton(
                    onPressed: () => showLegalSheet(context, isTerms: false),
                    child: Text(
                      'Privacy Policy',
                      style: VoltTheme.body(size: 12.5, color: VoltColors.emeraldBright),
                    ),
                  ),
                  Text('·', style: VoltTheme.body(color: VoltColors.inkMuted)),
                  TextButton(
                    onPressed: () => showLegalSheet(context, isTerms: true),
                    child: Text(
                      'Terms of Service',
                      style: VoltTheme.body(size: 12.5, color: VoltColors.emeraldBright),
                    ),
                  ),
                  Text('·', style: VoltTheme.body(color: VoltColors.inkMuted)),
                  TextButton(
                    onPressed: () => showGrievanceSheet(context, auth.api),
                    child: Text(
                      'Grievance Officer',
                      style: VoltTheme.body(size: 12.5, color: VoltColors.emeraldBright),
                    ),
                  ),
                ],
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

class _TabPill extends StatelessWidget {
  final String label;
  final bool selected;
  final VoidCallback onTap;

  const _TabPill({required this.label, required this.selected, required this.onTap});

  @override
  Widget build(BuildContext context) {
    return GestureDetector(
      onTap: onTap,
      child: AnimatedContainer(
        duration: const Duration(milliseconds: 160),
        padding: const EdgeInsets.symmetric(vertical: 11),
        decoration: BoxDecoration(
          color: selected ? VoltColors.darkCard : Colors.transparent,
          borderRadius: BorderRadius.circular(10),
        ),
        child: Text(
          label,
          textAlign: TextAlign.center,
          style: VoltTheme.body(
            size: 13.5,
            weight: FontWeight.w700,
            color: selected ? Colors.white : VoltColors.inkMuted,
          ),
        ),
      ),
    );
  }
}
