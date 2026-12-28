import 'package:material_ui/material_ui.dart';
import 'package:provider/provider.dart';
import 'package:travel_mate/data/location_service.dart';
import 'package:travel_mate/state/discovery_provider.dart';

class LocationPickerSheet extends StatefulWidget {
  const LocationPickerSheet({super.key});

  @override
  State<LocationPickerSheet> createState() => _LocationPickerSheetState();
}

class _LocationPickerSheetState extends State<LocationPickerSheet> {
  final _latController = TextEditingController();
  final _lngController = TextEditingController();
  String? _coordinateError;

  @override
  void initState() {
    super.initState();
    final active = context.read<DiscoveryProvider>().activeLocation;
    _latController.text = active.latitude.toStringAsFixed(4);
    _lngController.text = active.longitude.toStringAsFixed(4);
  }

  @override
  void dispose() {
    _latController.dispose();
    _lngController.dispose();
    super.dispose();
  }

  Future<void> _handleUseGps() async {
    final provider = context.read<DiscoveryProvider>();
    final result = await provider.requestCurrentLocation();
    if (!mounted) {
      return;
    }
    if (result.isGranted) {
      Navigator.of(context).pop();
    }
  }

  void _handlePreset(LocationResult preset) {
    context.read<DiscoveryProvider>().selectManualLocation(preset);
    Navigator.of(context).pop();
  }

  void _handleApplyCustom() {
    final lat = double.tryParse(_latController.text.trim());
    final lng = double.tryParse(_lngController.text.trim());

    if (lat == null || lat < -90.0 || lat > 90.0) {
      setState(() {
        _coordinateError = 'Latitude must be a number between -90 and 90.';
      });
      return;
    }
    if (lng == null || lng < -180.0 || lng > 180.0) {
      setState(() {
        _coordinateError = 'Longitude must be a number between -180 and 180.';
      });
      return;
    }

    setState(() {
      _coordinateError = null;
    });

    context.read<DiscoveryProvider>().selectManualLocation(
          LocationResult(
            latitude: lat,
            longitude: lng,
            label: 'Custom (${lat.toStringAsFixed(3)}, ${lng.toStringAsFixed(3)})',
            isManual: true,
          ),
        );
    Navigator.of(context).pop();
  }

  @override
  Widget build(BuildContext context) {
    final provider = context.watch<DiscoveryProvider>();
    final theme = Theme.of(context);

    return SafeArea(
      child: Padding(
        padding: EdgeInsets.only(
          left: 20,
          right: 20,
          top: 16,
          bottom: MediaQuery.of(context).viewInsets.bottom + 24,
        ),
        child: SingleChildScrollView(
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            mainAxisSize: MainAxisSize.min,
            children: [
              Row(
                mainAxisAlignment: MainAxisAlignment.spaceBetween,
                children: [
                  Text('Choose Starting Location', style: theme.textTheme.titleMedium),
                  IconButton(
                    tooltip: 'Close location picker',
                    onPressed: () => Navigator.of(context).pop(),
                    icon: const Icon(Icons.close),
                  ),
                ],
              ),
              Text(
                'We use your starting point only to measure distances and travel times to verified Sri Lankan destinations.',
                style: theme.textTheme.bodySmall,
              ),
              const SizedBox(height: 16),
              SizedBox(
                width: double.infinity,
                child: FilledButton.icon(
                  key: const Key('use_gps_button'),
                  onPressed: provider.isRequestingLocation ? null : _handleUseGps,
                  icon: provider.isRequestingLocation
                      ? const SizedBox(
                          width: 16,
                          height: 16,
                          child: CircularProgressIndicator(strokeWidth: 2),
                        )
                      : const Icon(Icons.my_location),
                  label: Text(
                    provider.isRequestingLocation ? 'Checking GPS...' : 'Use Current GPS',
                  ),
                ),
              ),
              if (provider.locationNotice != null) ...[
                const SizedBox(height: 12),
                Container(
                  key: const Key('gps_denial_notice'),
                  padding: const EdgeInsets.all(12),
                  decoration: BoxDecoration(
                    color: const Color(0xFFFFFBEB),
                    borderRadius: BorderRadius.circular(10),
                    border: Border.all(color: const Color(0xFFFDE68A)),
                  ),
                  child: Row(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      const Icon(
                        Icons.info_outline,
                        size: 18,
                        color: Color(0xFFB45309),
                      ),
                      const SizedBox(width: 8),
                      Expanded(
                        child: Text(
                          provider.locationNotice!,
                          style: const TextStyle(
                            fontSize: 12,
                            color: Color(0xFF92400E),
                          ),
                        ),
                      ),
                    ],
                  ),
                ),
              ],
              const SizedBox(height: 20),
              Text('Pilot District Presets', style: theme.textTheme.titleMedium),
              const SizedBox(height: 8),
              Wrap(
                spacing: 8,
                runSpacing: 8,
                children: PilotLocationPresets.all.map((preset) {
                  final isSelected = provider.activeLocation.label == preset.label &&
                      provider.activeLocation.isManual;
                  return ChoiceChip(
                    key: Key('preset_${preset.label}'),
                    label: Text(preset.label),
                    selected: isSelected,
                    onSelected: (_) => _handlePreset(preset),
                  );
                }).toList(growable: false),
              ),
              const SizedBox(height: 20),
              Text('Custom Coordinates', style: theme.textTheme.titleMedium),
              const SizedBox(height: 8),
              Row(
                children: [
                  Expanded(
                    child: TextField(
                      key: const Key('custom_lat_field'),
                      controller: _latController,
                      keyboardType: const TextInputType.numberWithOptions(
                        decimal: true,
                        signed: true,
                      ),
                      decoration: const InputDecoration(
                        labelText: 'Latitude',
                        border: OutlineInputBorder(),
                        isDense: true,
                      ),
                    ),
                  ),
                  const SizedBox(width: 12),
                  Expanded(
                    child: TextField(
                      key: const Key('custom_lng_field'),
                      controller: _lngController,
                      keyboardType: const TextInputType.numberWithOptions(
                        decimal: true,
                        signed: true,
                      ),
                      decoration: const InputDecoration(
                        labelText: 'Longitude',
                        border: OutlineInputBorder(),
                        isDense: true,
                      ),
                    ),
                  ),
                ],
              ),
              if (_coordinateError != null) ...[
                const SizedBox(height: 8),
                Text(
                  _coordinateError!,
                  style: const TextStyle(fontSize: 12, color: Color(0xFFBE123C)),
                ),
              ],
              const SizedBox(height: 12),
              SizedBox(
                width: double.infinity,
                child: OutlinedButton(
                  key: const Key('apply_custom_coords_button'),
                  onPressed: _handleApplyCustom,
                  child: const Text('Use Custom Coordinates'),
                ),
              ),
            ],
          ),
        ),
      ),
    );
  }
}
