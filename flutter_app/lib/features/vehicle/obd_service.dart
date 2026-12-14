import 'dart:async';
import 'dart:convert';
import 'dart:io';

import 'package:flutter/services.dart';
import 'package:flutter_blue_plus/flutter_blue_plus.dart';

import 'vehicle_profiles.dart';

enum ObdTransport { none, bluetooth, wifi, demo }

enum ObdConnectionState {
  disconnected,
  scanning,
  connecting,
  connected,
  unsupported,
  error,
}

class ObdDeviceItem {
  final String id;
  final String name;
  final int rssi;
  final BluetoothDevice? bleDevice;

  const ObdDeviceItem({
    required this.id,
    required this.name,
    required this.rssi,
    this.bleDevice,
  });
}

class ObdReadOutcome {
  final ObdConnectionState state;
  final double? socPercent;
  final String message;

  const ObdReadOutcome({
    required this.state,
    this.socPercent,
    required this.message,
  });
}

class Elm327Parser {
  /// Strictly parse SAE J1979 Mode 01 PID 5B (response `41 5B <byte>` -> A * 100 / 255).
  /// Never fabricates values: returns null on `NO DATA`, errors, or unparseable frames.
  static double? parsePid015BSoc(String rawResponse) {
    final upper = rawResponse.toUpperCase();
    if (upper.contains('NO DATA') ||
        upper.contains('UNABLE TO CONNECT') ||
        upper.contains('ERROR') ||
        upper.contains('?')) {
      return null;
    }
    final hexOnly = upper.replaceAll(RegExp(r'[^0-9A-F]'), '');
    final idx = hexOnly.indexOf('415B');
    if (idx < 0 || idx + 6 > hexOnly.length) {
      return null;
    }
    final byteHex = hexOnly.substring(idx + 4, idx + 6);
    final rawVal = int.tryParse(byteHex, radix: 16);
    if (rawVal == null) return null;
    return double.parse(((rawVal * 100.0) / 255.0).clamp(0.0, 100.0).toStringAsFixed(1));
  }
}

class BleObdService {
  StreamSubscription<List<ScanResult>>? _scanSub;
  BluetoothDevice? _activeDevice;

  Future<List<ObdDeviceItem>> scan({Duration timeout = const Duration(seconds: 6)}) async {
    try {
      final supported = await FlutterBluePlus.isSupported;
      if (!supported) {
        throw const SocketException('Bluetooth Low Energy is not supported on this device.');
      }
      final state = await FlutterBluePlus.adapterState.first;
      if (state != BluetoothAdapterState.on) {
        throw const SocketException('Bluetooth is turned off. Enable Bluetooth and retry.');
      }

      final found = <String, ObdDeviceItem>{};
      await _scanSub?.cancel();
      _scanSub = FlutterBluePlus.scanResults.listen((results) {
        for (final r in results) {
          final id = r.device.remoteId.str;
          final advName = r.advertisementData.advName.trim();
          final platName = r.device.platformName.trim();
          final label = platName.isNotEmpty
              ? platName
              : (advName.isNotEmpty ? advName : 'OBD / BLE ($id)');
          found[id] = ObdDeviceItem(
            id: id,
            name: label,
            rssi: r.rssi,
            bleDevice: r.device,
          );
        }
      });

      await FlutterBluePlus.startScan(timeout: timeout, androidUsesFineLocation: false);
      await Future.delayed(timeout);
      await FlutterBluePlus.stopScan();
      await _scanSub?.cancel();
      final list = found.values.toList()..sort((a, b) => b.rssi.compareTo(a.rssi));
      return list;
    } on FlutterBluePlusException catch (e) {
      throw Exception(e.description ?? 'Bluetooth error (${e.code}).');
    } on PlatformException catch (e) {
      throw Exception(e.message ?? 'Bluetooth permission or adapter error.');
    }
  }

  Future<ObdReadOutcome> connectAndRead({
    required BluetoothDevice device,
    required VehicleObdProfile profile,
  }) async {
    try {
      await disconnect();
      _activeDevice = device;
      await device.connect(license: License.nonprofit, timeout: const Duration(seconds: 10));

      if (!profile.supportsLiveObd || profile.pidCommand == null) {
        await disconnect();
        return ObdReadOutcome(
          state: ObdConnectionState.unsupported,
          message: VehicleProfileRegistry.unsupportedMessage,
        );
      }

      final services = await device.discoverServices();
      BluetoothCharacteristic? writeChar;
      BluetoothCharacteristic? notifyChar;

      for (final svc in services) {
        for (final c in svc.characteristics) {
          if (writeChar == null &&
              (c.properties.write || c.properties.writeWithoutResponse)) {
            writeChar = c;
          }
          if (notifyChar == null && (c.properties.notify || c.properties.indicate)) {
            notifyChar = c;
          }
        }
      }

      if (writeChar == null || notifyChar == null) {
        await disconnect();
        return const ObdReadOutcome(
          state: ObdConnectionState.error,
          message: 'Compatible ELM327 serial GATT service was not found on this BLE device.',
        );
      }

      await notifyChar.setNotifyValue(true);

      Future<String> sendAt(String cmd) async {
        final buf = StringBuffer();
        final completer = Completer<String>();
        late StreamSubscription<List<int>> sub;
        sub = notifyChar!.onValueReceived.listen((bytes) {
          buf.write(utf8.decode(bytes, allowMalformed: true));
          if (buf.toString().contains('>') && !completer.isCompleted) {
            completer.complete(buf.toString());
          }
        });
        try {
          await writeChar!.write(
            utf8.encode('$cmd\r'),
            withoutResponse: writeChar.properties.writeWithoutResponse && !writeChar.properties.write,
          );
          return await completer.future.timeout(const Duration(seconds: 4));
        } finally {
          await sub.cancel();
        }
      }

      for (final cmd in profile.initCommands) {
        await sendAt(cmd);
      }
      final raw = await sendAt(profile.pidCommand!);
      final soc = Elm327Parser.parsePid015BSoc(raw);
      if (soc == null) {
        return const ObdReadOutcome(
          state: ObdConnectionState.unsupported,
          message: VehicleProfileRegistry.unsupportedMessage,
        );
      }
      return ObdReadOutcome(
        state: ObdConnectionState.connected,
        socPercent: soc,
        message: 'Connected via Bluetooth OBD · Live SoC ${soc.toStringAsFixed(0)}%',
      );
    } on TimeoutException {
      return const ObdReadOutcome(
        state: ObdConnectionState.error,
        message: 'ELM327 adapter timed out. Check ignition/accessory mode and retry.',
      );
    } catch (e) {
      return ObdReadOutcome(
        state: ObdConnectionState.error,
        message: 'Bluetooth OBD error: $e',
      );
    }
  }

  Future<void> disconnect() async {
    await _scanSub?.cancel();
    _scanSub = null;
    try {
      await FlutterBluePlus.stopScan();
    } catch (_) {}
    try {
      await _activeDevice?.disconnect();
    } catch (_) {}
    _activeDevice = null;
  }
}

class WifiObdService {
  Socket? _socket;

  Future<ObdReadOutcome> connectAndRead({
    required VehicleObdProfile profile,
    String host = '192.168.0.10',
    int port = 35000,
  }) async {
    try {
      await disconnect();
      if (!profile.supportsLiveObd || profile.pidCommand == null) {
        return ObdReadOutcome(
          state: ObdConnectionState.unsupported,
          message: VehicleProfileRegistry.unsupportedMessage,
        );
      }

      _socket = await Socket.connect(host, port, timeout: const Duration(seconds: 5));
      final broadcast = _socket!.asBroadcastStream();

      Future<String> sendAt(String cmd) async {
        final buf = StringBuffer();
        final completer = Completer<String>();
        late StreamSubscription<List<int>> sub;
        sub = broadcast.listen((bytes) {
          buf.write(utf8.decode(bytes, allowMalformed: true));
          if (buf.toString().contains('>') && !completer.isCompleted) {
            completer.complete(buf.toString());
          }
        });
        try {
          _socket!.write('$cmd\r');
          await _socket!.flush();
          return await completer.future.timeout(const Duration(seconds: 4));
        } finally {
          await sub.cancel();
        }
      }

      for (final cmd in profile.initCommands) {
        await sendAt(cmd);
      }
      final raw = await sendAt(profile.pidCommand!);
      final soc = Elm327Parser.parsePid015BSoc(raw);
      if (soc == null) {
        return const ObdReadOutcome(
          state: ObdConnectionState.unsupported,
          message: VehicleProfileRegistry.unsupportedMessage,
        );
      }
      return ObdReadOutcome(
        state: ObdConnectionState.connected,
        socPercent: soc,
        message: 'Connected to Wi-Fi OBD ($host:$port) · Live SoC ${soc.toStringAsFixed(0)}%',
      );
    } on SocketException catch (e) {
      return ObdReadOutcome(
        state: ObdConnectionState.error,
        message: 'Could not reach Wi-Fi OBD at $host:$port (${e.message}). Join the dongle Wi-Fi first.',
      );
    } on TimeoutException {
      return const ObdReadOutcome(
        state: ObdConnectionState.error,
        message: 'Wi-Fi OBD timed out. Ensure ignition is ON and phone is on dongle Wi-Fi.',
      );
    } catch (e) {
      return ObdReadOutcome(
        state: ObdConnectionState.error,
        message: 'Wi-Fi OBD error: $e',
      );
    }
  }

  Future<void> disconnect() async {
    try {
      await _socket?.close();
    } catch (_) {}
    _socket = null;
  }
}
