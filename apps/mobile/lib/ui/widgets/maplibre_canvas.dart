import 'dart:math' as math;

import 'package:maplibre_gl/maplibre_gl.dart';
import 'package:material_ui/material_ui.dart';
import 'package:travel_mate/core/config.dart';
import 'package:travel_mate/data/location_service.dart';
import 'package:travel_mate/data/models.dart';

typedef MapCanvasBuilder = Widget Function(
  BuildContext context, {
  required LocationResult origin,
  required double radiusKm,
  required List<DestinationSummary> destinations,
  required String? selectedDestinationId,
  required ValueChanged<DestinationSummary> onSelectDestination,
  required void Function(double lat, double lng) onSearchThisArea,
});

class MapLibreCanvas extends StatefulWidget {
  const MapLibreCanvas({
    super.key,
    required this.origin,
    required this.radiusKm,
    required this.destinations,
    required this.selectedDestinationId,
    required this.onSelectDestination,
    required this.onSearchThisArea,
  });

  final LocationResult origin;
  final double radiusKm;
  final List<DestinationSummary> destinations;
  final String? selectedDestinationId;
  final ValueChanged<DestinationSummary> onSelectDestination;
  final void Function(double lat, double lng) onSearchThisArea;

  @override
  State<MapLibreCanvas> createState() => _MapLibreCanvasState();
}

class _MapLibreCanvasState extends State<MapLibreCanvas> {
  MapLibreMapController? _controller;
  bool _styleLoaded = false;
  bool _hasPanned = false;
  LatLng? _cameraCenter;
  final Map<String, DestinationSummary> _circleIdToDestination = {};

  @override
  void didUpdateWidget(covariant MapLibreCanvas oldWidget) {
    super.didUpdateWidget(oldWidget);
    if (_styleLoaded &&
        (oldWidget.origin != widget.origin ||
            oldWidget.radiusKm != widget.radiusKm ||
            oldWidget.destinations != widget.destinations ||
            oldWidget.selectedDestinationId != widget.selectedDestinationId)) {
      _syncMapAnnotations();
    }
  }

  @override
  void dispose() {
    _controller?.onCircleTapped.remove(_handleCircleTapped);
    super.dispose();
  }

  void _onMapCreated(MapLibreMapController controller) {
    _controller = controller;
    controller.onCircleTapped.add(_handleCircleTapped);
  }

  void _onStyleLoaded() {
    _styleLoaded = true;
    _syncMapAnnotations();
  }

  void _handleCircleTapped(Circle circle) {
    final dest = _circleIdToDestination[circle.id];
    if (dest != null) {
      widget.onSelectDestination(dest);
    }
  }

  void _onCameraIdle() {
    final position = _controller?.cameraPosition;
    if (position == null) {
      return;
    }
    final target = position.target;
    final movedEnough =
        (target.latitude - widget.origin.latitude).abs() > 0.002 ||
            (target.longitude - widget.origin.longitude).abs() > 0.002;
    if (mounted) {
      setState(() {
        _cameraCenter = target;
        _hasPanned = movedEnough;
      });
    }
  }

  List<LatLng> _buildRadiusRing(double lat, double lng, double radiusKm) {
    const segments = 48;
    final latRad = lat * math.pi / 180.0;
    final dLat = radiusKm / 111.32;
    final cosLat = math.cos(latRad).abs().clamp(0.01, 1.0);
    final dLng = radiusKm / (111.32 * cosLat);

    final ring = <LatLng>[];
    for (var i = 0; i <= segments; i++) {
      final angle = (2.0 * math.pi * i) / segments;
      ring.add(
        LatLng(
          lat + dLat * math.sin(angle),
          lng + dLng * math.cos(angle),
        ),
      );
    }
    return ring;
  }

  Future<void> _syncMapAnnotations() async {
    final controller = _controller;
    if (controller == null || !_styleLoaded) {
      return;
    }

    await controller.clearFills();
    await controller.clearCircles();
    _circleIdToDestination.clear();

    // 1. Search radius polygon around active origin
    final ring = _buildRadiusRing(
      widget.origin.latitude,
      widget.origin.longitude,
      widget.radiusKm,
    );
    await controller.addFill(
      FillOptions(
        geometry: [ring],
        fillColor: '#0F5C6E',
        fillOpacity: 0.12,
        fillOutlineColor: '#0F5C6E',
      ),
    );

    // 2. Active user origin marker
    await controller.addCircle(
      CircleOptions(
        geometry: LatLng(widget.origin.latitude, widget.origin.longitude),
        circleRadius: 8,
        circleColor: '#0284C7',
        circleStrokeWidth: 2.5,
        circleStrokeColor: '#FFFFFF',
      ),
    );

    // 3. Verified destination markers
    for (final dest in widget.destinations) {
      final isSelected = dest.id == widget.selectedDestinationId;
      final circle = await controller.addCircle(
        CircleOptions(
          geometry: LatLng(dest.latitude, dest.longitude),
          circleRadius: isSelected ? 10 : 7.5,
          circleColor: isSelected ? '#EA580C' : '#0F5C6E',
          circleStrokeWidth: 2,
          circleStrokeColor: '#FFFFFF',
        ),
      );
      _circleIdToDestination[circle.id] = dest;
    }
  }

  @override
  Widget build(BuildContext context) {
    return Stack(
      children: [
        MapLibreMap(
          styleString: AppConfig.mapStyleUrl,
          initialCameraPosition: CameraPosition(
            target: LatLng(widget.origin.latitude, widget.origin.longitude),
            zoom: 11.5,
          ),
          trackCameraPosition: true,
          onMapCreated: _onMapCreated,
          onStyleLoadedCallback: _onStyleLoaded,
          onCameraIdle: _onCameraIdle,
        ),
        if (_hasPanned && _cameraCenter != null)
          Positioned(
            top: 12,
            left: 0,
            right: 0,
            child: Center(
              child: FilledButton.tonalIcon(
                key: const Key('search_this_area_button'),
                onPressed: () {
                  final center = _cameraCenter!;
                  setState(() => _hasPanned = false);
                  widget.onSearchThisArea(center.latitude, center.longitude);
                },
                icon: const Icon(Icons.search, size: 18),
                label: const Text('Search this area'),
              ),
            ),
          ),
      ],
    );
  }
}
