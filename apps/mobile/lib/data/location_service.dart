import 'package:flutter/foundation.dart';
import 'package:geolocator/geolocator.dart';

enum LocationPermissionStatus {
  granted,
  denied,
  deniedForever,
  serviceDisabled,
}

@immutable
class LocationResult {
  const LocationResult({
    required this.latitude,
    required this.longitude,
    required this.label,
    required this.isManual,
  });

  final double latitude;
  final double longitude;
  final String label;
  final bool isManual;
}

@immutable
class LocationLookupResult {
  const LocationLookupResult({
    required this.status,
    this.location,
    this.message,
  });

  final LocationPermissionStatus status;
  final LocationResult? location;
  final String? message;

  bool get isGranted =>
      status == LocationPermissionStatus.granted && location != null;
}

class PilotLocationPresets {
  const PilotLocationPresets._();

  static const LocationResult kandy = LocationResult(
    latitude: 7.2906,
    longitude: 80.6337,
    label: 'Kandy',
    isManual: true,
  );

  static const LocationResult nuwaraEliya = LocationResult(
    latitude: 6.9497,
    longitude: 80.7891,
    label: 'Nuwara Eliya',
    isManual: true,
  );

  static const LocationResult galle = LocationResult(
    latitude: 6.0535,
    longitude: 80.2210,
    label: 'Galle',
    isManual: true,
  );

  static const List<LocationResult> all = [
    kandy,
    nuwaraEliya,
    galle,
  ];
}

abstract class LocationService {
  Future<LocationLookupResult> getCurrentLocation();
}

class GeolocatorLocationService implements LocationService {
  const GeolocatorLocationService();

  @override
  Future<LocationLookupResult> getCurrentLocation() async {
    final serviceEnabled = await Geolocator.isLocationServiceEnabled();
    if (!serviceEnabled) {
      return const LocationLookupResult(
        status: LocationPermissionStatus.serviceDisabled,
        message:
            'Location services are turned off. Choose a pilot district or enter coordinates manually.',
      );
    }

    var permission = await Geolocator.checkPermission();
    if (permission == LocationPermission.denied) {
      permission = await Geolocator.requestPermission();
    }

    if (permission == LocationPermission.denied) {
      return const LocationLookupResult(
        status: LocationPermissionStatus.denied,
        message:
            'Location permission was denied. You can still discover destinations by selecting a pilot district or entering coordinates below.',
      );
    }

    if (permission == LocationPermission.deniedForever) {
      return const LocationLookupResult(
        status: LocationPermissionStatus.deniedForever,
        message:
            'Location permission is permanently denied in device settings. Select a pilot district or enter coordinates manually.',
      );
    }

    final position = await Geolocator.getCurrentPosition();
    return LocationLookupResult(
      status: LocationPermissionStatus.granted,
      location: LocationResult(
        latitude: position.latitude,
        longitude: position.longitude,
        label: 'Current GPS Location',
        isManual: false,
      ),
    );
  }
}
