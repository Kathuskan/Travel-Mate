import 'package:material_ui/material_ui.dart';
import 'package:provider/provider.dart';
import 'package:travel_mate/data/models.dart';
import 'package:travel_mate/state/discovery_provider.dart';
import 'package:travel_mate/ui/widgets/filter_bottom_sheet.dart';
import 'package:travel_mate/ui/widgets/location_picker_sheet.dart';

class HomeScreen extends StatefulWidget {
  const HomeScreen({super.key});

  @override
  State<HomeScreen> createState() => _HomeScreenState();
}

class _HomeScreenState extends State<HomeScreen> {
  final _keywordController = TextEditingController();

  @override
  void dispose() {
    _keywordController.dispose();
    super.dispose();
  }

  void _openLocationPicker() {
    showModalBottomSheet<void>(
      context: context,
      isScrollControlled: true,
      builder: (_) => const LocationPickerSheet(),
    );
  }

  void _openFilterSheet() {
    showModalBottomSheet<void>(
      context: context,
      isScrollControlled: true,
      builder: (_) => const FilterBottomSheet(),
    );
  }

  void _submitSearch() {
    final provider = context.read<DiscoveryProvider>();
    provider.setKeyword(_keywordController.text);
    provider.runSearch();
  }

  String _modeLabel(TravelMode mode) {
    switch (mode) {
      case TravelMode.walking:
        return 'Walking';
      case TravelMode.driving:
        return 'Driving';
      case TravelMode.cycling:
        return 'Cycling';
    }
  }

  String _feeLabel(FeeType feeType) {
    switch (feeType) {
      case FeeType.free:
        return 'Free only';
      case FeeType.paid:
        return 'Paid only';
      case FeeType.both:
        return 'All fees';
    }
  }

  @override
  Widget build(BuildContext context) {
    final provider = context.watch<DiscoveryProvider>();
    final theme = Theme.of(context);
    final activeLoc = provider.activeLocation;

    return ListView(
      padding: const EdgeInsets.fromLTRB(16, 12, 16, 96),
      children: [
        // Top Location Selector Bar
        InkWell(
          key: const Key('location_selector_bar'),
          onTap: _openLocationPicker,
          borderRadius: BorderRadius.circular(12),
          child: Container(
            padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 12),
            decoration: BoxDecoration(
              color: Colors.white,
              borderRadius: BorderRadius.circular(12),
              border: Border.all(color: const Color(0xFFE2E8F0)),
            ),
            child: Row(
              children: [
                Icon(
                  activeLoc.isManual ? Icons.place_outlined : Icons.my_location,
                  color: theme.colorScheme.primary,
                ),
                const SizedBox(width: 10),
                Expanded(
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Text(
                        activeLoc.label,
                        style: theme.textTheme.titleMedium,
                      ),
                      Text(
                        '${activeLoc.latitude.toStringAsFixed(4)}, '
                        '${activeLoc.longitude.toStringAsFixed(4)}'
                        '${activeLoc.isManual ? ' · Manual preset' : ' · GPS'}',
                        style: theme.textTheme.bodySmall,
                      ),
                    ],
                  ),
                ),
                const Text(
                  'Change',
                  style: TextStyle(
                    fontSize: 13,
                    fontWeight: FontWeight.w600,
                    color: Color(0xFF0F5C6E),
                  ),
                ),
              ],
            ),
          ),
        ),

        if (provider.locationNotice != null) ...[
          const SizedBox(height: 10),
          Container(
            padding: const EdgeInsets.all(10),
            decoration: BoxDecoration(
              color: const Color(0xFFFFFBEB),
              borderRadius: BorderRadius.circular(10),
              border: Border.all(color: const Color(0xFFFDE68A)),
            ),
            child: Text(
              provider.locationNotice!,
              style: const TextStyle(fontSize: 12, color: Color(0xFF92400E)),
            ),
          ),
        ],

        const SizedBox(height: 14),

        // Keyword Search Field + Search Button
        Row(
          children: [
            Expanded(
              child: TextField(
                key: const Key('keyword_search_field'),
                controller: _keywordController,
                textInputAction: TextInputAction.search,
                onSubmitted: (_) => _submitSearch(),
                decoration: InputDecoration(
                  hintText: 'Search waterfalls, temples, beaches...',
                  prefixIcon: const Icon(Icons.search),
                  filled: true,
                  fillColor: Colors.white,
                  isDense: true,
                  border: OutlineInputBorder(
                    borderRadius: BorderRadius.circular(12),
                  ),
                ),
              ),
            ),
            const SizedBox(width: 8),
            FilledButton(
              key: const Key('run_search_button'),
              onPressed: provider.isSearching ? null : _submitSearch,
              child: const Text('Search'),
            ),
          ],
        ),

        const SizedBox(height: 12),

        // Active Filter Chips + Filters Button
        SingleChildScrollView(
          scrollDirection: Axis.horizontal,
          child: Row(
            children: [
              ActionChip(
                key: const Key('open_filters_button'),
                avatar: const Icon(Icons.tune, size: 18),
                label: const Text('Filters'),
                onPressed: _openFilterSheet,
              ),
              const SizedBox(width: 8),
              Chip(label: Text('Radius: ${provider.radiusKm.round()} km')),
              const SizedBox(width: 8),
              Chip(label: Text(_modeLabel(provider.travelMode))),
              if (provider.maxTravelMinutes != null) ...[
                const SizedBox(width: 8),
                Chip(label: Text('Max ${provider.maxTravelMinutes!.round()} min')),
              ],
              const SizedBox(width: 8),
              Chip(label: Text(_feeLabel(provider.feeType))),
              if (provider.selectedCategorySlugs.isNotEmpty) ...[
                const SizedBox(width: 8),
                Chip(label: Text('${provider.selectedCategorySlugs.length} categories')),
              ],
            ],
          ),
        ),

        // Compact Search Status Strip (full result cards arrive in T-11)
        if (provider.isSearching) ...[
          const SizedBox(height: 14),
          const LinearProgressIndicator(),
        ] else if (provider.searchError != null) ...[
          const SizedBox(height: 12),
          Text(
            provider.searchError!,
            style: const TextStyle(fontSize: 12, color: Color(0xFFBE123C)),
          ),
        ] else if (provider.searchResponse != null) ...[
          const SizedBox(height: 12),
          Container(
            key: const Key('search_summary_banner'),
            padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 10),
            decoration: BoxDecoration(
              color: const Color(0xFFF0F9FF),
              borderRadius: BorderRadius.circular(10),
              border: Border.all(color: const Color(0xFFBAE6FD)),
            ),
            child: Text(
              'Found ${provider.searchResponse!.total} verified destinations '
              '(${provider.searchResponse!.completeness.apiValue}).',
              style: const TextStyle(fontSize: 13, color: Color(0xFF0C4A6E)),
            ),
          ),
        ],

        const SizedBox(height: 20),

        // Category Tiles Grid
        Text('Explore by Category', style: theme.textTheme.titleMedium),
        const SizedBox(height: 10),

        if (provider.isLoadingCategories)
          const Padding(
            padding: EdgeInsets.symmetric(vertical: 24),
            child: Center(child: CircularProgressIndicator()),
          )
        else if (provider.errorMessage != null)
          Container(
            padding: const EdgeInsets.all(12),
            decoration: BoxDecoration(
              color: const Color(0xFFFFF1F2),
              borderRadius: BorderRadius.circular(12),
              border: Border.all(color: const Color(0xFFFECDD3)),
            ),
            child: Row(
              children: [
                const Icon(Icons.error_outline, color: Color(0xFFBE123C)),
                const SizedBox(width: 10),
                Expanded(
                  child: Text(
                    provider.errorMessage!,
                    style: const TextStyle(fontSize: 13, color: Color(0xFF9F1239)),
                  ),
                ),
                TextButton(
                  onPressed: provider.loadCategories,
                  child: const Text('Retry'),
                ),
              ],
            ),
          )
        else if (provider.categories.isEmpty)
          Text(
            'No categories loaded yet.',
            style: theme.textTheme.bodySmall,
          )
        else
          GridView.builder(
            shrinkWrap: true,
            physics: const NeverScrollableScrollPhysics(),
            itemCount: provider.categories.length,
            gridDelegate: const SliverGridDelegateWithFixedCrossAxisCount(
              crossAxisCount: 2,
              mainAxisSpacing: 10,
              crossAxisSpacing: 10,
              childAspectRatio: 2.5,
            ),
            itemBuilder: (context, index) {
              final cat = provider.categories[index];
              final isSelected = provider.selectedCategorySlugs.contains(cat.slug);
              return InkWell(
                key: Key('category_tile_${cat.slug}'),
                onTap: () => provider.toggleCategory(cat.slug),
                borderRadius: BorderRadius.circular(12),
                child: Container(
                  padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 10),
                  decoration: BoxDecoration(
                    color: isSelected
                        ? theme.colorScheme.primaryContainer
                        : Colors.white,
                    borderRadius: BorderRadius.circular(12),
                    border: Border.all(
                      color: isSelected
                          ? theme.colorScheme.primary
                          : const Color(0xFFE2E8F0),
                    ),
                  ),
                  child: Row(
                    children: [
                      Icon(
                        isSelected ? Icons.check_circle : Icons.explore_outlined,
                        size: 18,
                        color: theme.colorScheme.primary,
                      ),
                      const SizedBox(width: 8),
                      Expanded(
                        child: Text(
                          cat.name,
                          maxLines: 2,
                          overflow: TextOverflow.ellipsis,
                          style: theme.textTheme.bodyMedium?.copyWith(
                            fontWeight: FontWeight.w600,
                            fontSize: 13,
                          ),
                        ),
                      ),
                    ],
                  ),
                ),
              );
            },
          ),
      ],
    );
  }
}
