import 'package:material_ui/material_ui.dart';
import 'package:provider/provider.dart';
import 'package:travel_mate/data/models.dart';
import 'package:travel_mate/state/discovery_provider.dart';

class FilterBottomSheet extends StatefulWidget {
  const FilterBottomSheet({super.key});

  @override
  State<FilterBottomSheet> createState() => _FilterBottomSheetState();
}

class _FilterBottomSheetState extends State<FilterBottomSheet> {
  late double _radiusKm;
  late bool _hasMaxTravelTime;
  late double _maxTravelMinutes;
  late TravelMode _travelMode;
  late FeeType _feeType;
  late Set<String> _selectedCategories;

  @override
  void initState() {
    super.initState();
    final provider = context.read<DiscoveryProvider>();
    _radiusKm = provider.radiusKm;
    _hasMaxTravelTime = provider.maxTravelMinutes != null;
    _maxTravelMinutes = provider.maxTravelMinutes ?? 30.0;
    _travelMode = provider.travelMode;
    _feeType = provider.feeType;
    _selectedCategories = Set<String>.from(provider.selectedCategorySlugs);
  }

  void _handleReset() {
    setState(() {
      _radiusKm = 10.0;
      _hasMaxTravelTime = false;
      _maxTravelMinutes = 30.0;
      _travelMode = TravelMode.driving;
      _feeType = FeeType.both;
      _selectedCategories.clear();
    });
  }

  Future<void> _handleApply() async {
    final provider = context.read<DiscoveryProvider>();
    provider.updateFilters(
      radiusKm: _radiusKm,
      maxTravelMinutes: _hasMaxTravelTime ? _maxTravelMinutes : null,
      clearMaxTravelMinutes: !_hasMaxTravelTime,
      travelMode: _travelMode,
      feeType: _feeType,
      selectedCategorySlugs: _selectedCategories,
    );
    Navigator.of(context).pop();
    await provider.runSearch();
  }

  @override
  Widget build(BuildContext context) {
    final categories = context.watch<DiscoveryProvider>().categories;
    final theme = Theme.of(context);

    return SafeArea(
      child: Padding(
        padding: const EdgeInsets.fromLTRB(20, 16, 20, 24),
        child: SingleChildScrollView(
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            mainAxisSize: MainAxisSize.min,
            children: [
              Row(
                mainAxisAlignment: MainAxisAlignment.spaceBetween,
                children: [
                  Text('Search Filters', style: theme.textTheme.titleMedium),
                  TextButton(
                    key: const Key('reset_filters_button'),
                    onPressed: _handleReset,
                    child: const Text('Reset'),
                  ),
                ],
              ),
              const SizedBox(height: 12),

              // 1. Radius (km) — Straight-line geographic distance
              Row(
                mainAxisAlignment: MainAxisAlignment.spaceBetween,
                children: [
                  Text('Radius (km)', style: theme.textTheme.titleMedium),
                  Text(
                    '${_radiusKm.round()} km',
                    style: theme.textTheme.titleMedium?.copyWith(
                      color: theme.colorScheme.primary,
                    ),
                  ),
                ],
              ),
              const SizedBox(height: 2),
              Text(
                'How far away the destination is geographically (straight-line).',
                style: theme.textTheme.bodySmall,
              ),
              Slider(
                key: const Key('radius_slider'),
                value: _radiusKm,
                min: 1,
                max: 100,
                divisions: 99,
                label: '${_radiusKm.round()} km',
                onChanged: (value) => setState(() => _radiusKm = value),
              ),
              const Divider(height: 24),

              // 2. Max Travel Time (min) — Estimated one-way journey time
              Row(
                mainAxisAlignment: MainAxisAlignment.spaceBetween,
                children: [
                  Expanded(
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Text('Max Travel Time (min)', style: theme.textTheme.titleMedium),
                        const SizedBox(height: 2),
                        Text(
                          'Maximum estimated one-way journey time.',
                          style: theme.textTheme.bodySmall,
                        ),
                      ],
                    ),
                  ),
                  Switch(
                    key: const Key('max_travel_time_switch'),
                    value: _hasMaxTravelTime,
                    onChanged: (enabled) => setState(() => _hasMaxTravelTime = enabled),
                  ),
                ],
              ),
              if (_hasMaxTravelTime) ...[
                const SizedBox(height: 4),
                Align(
                  alignment: Alignment.centerRight,
                  child: Text(
                    'Up to ${_maxTravelMinutes.round()} min',
                    style: theme.textTheme.bodyMedium?.copyWith(
                      fontWeight: FontWeight.w600,
                      color: theme.colorScheme.primary,
                    ),
                  ),
                ),
                Slider(
                  key: const Key('max_travel_time_slider'),
                  value: _maxTravelMinutes,
                  min: 5,
                  max: 180,
                  divisions: 35,
                  label: '${_maxTravelMinutes.round()} min',
                  onChanged: (value) => setState(() => _maxTravelMinutes = value),
                ),
              ] else
                Padding(
                  padding: const EdgeInsets.only(top: 4, bottom: 8),
                  child: Text(
                    'Optional — currently no travel-time limit.',
                    style: theme.textTheme.bodySmall,
                  ),
                ),
              const Divider(height: 24),

              // 3. Travel Mode
              Text('Travel Mode', style: theme.textTheme.titleMedium),
              const SizedBox(height: 8),
              SizedBox(
                width: double.infinity,
                child: SegmentedButton<TravelMode>(
                  key: const Key('travel_mode_selector'),
                  segments: const [
                    ButtonSegment(
                      value: TravelMode.walking,
                      label: Text('Walking'),
                      icon: Icon(Icons.directions_walk, size: 18),
                    ),
                    ButtonSegment(
                      value: TravelMode.driving,
                      label: Text('Driving'),
                      icon: Icon(Icons.directions_car, size: 18),
                    ),
                    ButtonSegment(
                      value: TravelMode.cycling,
                      label: Text('Cycling'),
                      icon: Icon(Icons.directions_bike, size: 18),
                    ),
                  ],
                  selected: {_travelMode},
                  onSelectionChanged: (selection) {
                    setState(() => _travelMode = selection.first);
                  },
                ),
              ),
              const SizedBox(height: 20),

              // 4. Fee Type
              Text('Entrance Fee', style: theme.textTheme.titleMedium),
              const SizedBox(height: 4),
              Text(
                'Free shows only verified free places (unconfirmed fees are excluded).',
                style: theme.textTheme.bodySmall,
              ),
              const SizedBox(height: 8),
              SizedBox(
                width: double.infinity,
                child: SegmentedButton<FeeType>(
                  key: const Key('fee_type_selector'),
                  segments: const [
                    ButtonSegment(value: FeeType.free, label: Text('Free')),
                    ButtonSegment(value: FeeType.paid, label: Text('Paid')),
                    ButtonSegment(value: FeeType.both, label: Text('Both')),
                  ],
                  selected: {_feeType},
                  onSelectionChanged: (selection) {
                    setState(() => _feeType = selection.first);
                  },
                ),
              ),
              const SizedBox(height: 20),

              // 5. Categories
              if (categories.isNotEmpty) ...[
                Text('Categories', style: theme.textTheme.titleMedium),
                const SizedBox(height: 8),
                Wrap(
                  spacing: 8,
                  runSpacing: 8,
                  children: categories.map((cat) {
                    final selected = _selectedCategories.contains(cat.slug);
                    return FilterChip(
                      key: Key('filter_cat_${cat.slug}'),
                      label: Text(cat.name),
                      selected: selected,
                      onSelected: (isSelected) {
                        setState(() {
                          if (isSelected) {
                            _selectedCategories.add(cat.slug);
                          } else {
                            _selectedCategories.remove(cat.slug);
                          }
                        });
                      },
                    );
                  }).toList(growable: false),
                ),
                const SizedBox(height: 24),
              ],

              SizedBox(
                width: double.infinity,
                child: FilledButton(
                  key: const Key('apply_filters_button'),
                  onPressed: _handleApply,
                  child: const Text('Apply Filters'),
                ),
              ),
            ],
          ),
        ),
      ),
    );
  }
}
