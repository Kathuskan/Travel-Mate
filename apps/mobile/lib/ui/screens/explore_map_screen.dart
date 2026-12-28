import 'package:material_ui/material_ui.dart';
import 'package:provider/provider.dart';
import 'package:travel_mate/core/theme.dart';
import 'package:travel_mate/data/location_service.dart';
import 'package:travel_mate/data/models.dart';
import 'package:travel_mate/state/discovery_provider.dart';
import 'package:travel_mate/ui/screens/destination_detail_screen.dart';
import 'package:travel_mate/ui/widgets/destination_card.dart';
import 'package:travel_mate/ui/widgets/filter_bottom_sheet.dart';
import 'package:travel_mate/ui/widgets/maplibre_canvas.dart';

class ExploreMapScreen extends StatefulWidget {
  const ExploreMapScreen({
    super.key,
    this.mapCanvasBuilder,
    this.onViewDetails,
    this.onLaunchUrl,
  });

  final MapCanvasBuilder? mapCanvasBuilder;
  final ValueChanged<DestinationSummary>? onViewDetails;
  final LaunchUrlCallback? onLaunchUrl;

  @override
  State<ExploreMapScreen> createState() => _ExploreMapScreenState();
}

class _ExploreMapScreenState extends State<ExploreMapScreen> {
  String? _selectedDestinationId;

  void _openFilters() {
    showModalBottomSheet<void>(
      context: context,
      isScrollControlled: true,
      builder: (_) => const FilterBottomSheet(),
    );
  }

  void _openAccessibleListAlternative(List<DestinationSummary> results) {
    showModalBottomSheet<void>(
      context: context,
      isScrollControlled: true,
      builder: (sheetContext) {
        return SafeArea(
          child: Padding(
            padding: const EdgeInsets.fromLTRB(16, 16, 16, 24),
            child: Column(
              mainAxisSize: MainAxisSize.min,
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Row(
                  mainAxisAlignment: MainAxisAlignment.spaceBetween,
                  children: [
                    Text(
                      'Accessible Places List (${results.length})',
                      style: Theme.of(sheetContext).textTheme.titleMedium,
                    ),
                    IconButton(
                      tooltip: 'Close places list',
                      onPressed: () => Navigator.of(sheetContext).pop(),
                      icon: const Icon(Icons.close),
                    ),
                  ],
                ),
                const SizedBox(height: 8),
                if (results.isEmpty)
                  const Padding(
                    padding: EdgeInsets.symmetric(vertical: 16),
                    child: Text('No matching destinations to list.'),
                  )
                else
                  ConstrainedBox(
                    constraints: const BoxConstraints(maxHeight: 360),
                    child: ListView.separated(
                      shrinkWrap: true,
                      itemCount: results.length,
                      separatorBuilder: (_, _) => const SizedBox(height: 8),
                      itemBuilder: (_, index) {
                        final item = results[index];
                        return DestinationCard(
                          destination: item,
                          onTap: () {
                            Navigator.of(sheetContext).pop();
                            setState(() => _selectedDestinationId = item.id);
                          },
                        );
                      },
                    ),
                  ),
              ],
            ),
          ),
        );
      },
    );
  }

  void _handleSearchThisArea(double lat, double lng) {
    final provider = context.read<DiscoveryProvider>();
    provider.selectManualLocation(
      LocationResult(
        latitude: lat,
        longitude: lng,
        label: 'Map Area (${lat.toStringAsFixed(3)}, ${lng.toStringAsFixed(3)})',
        isManual: true,
      ),
    );
    provider.runSearch();
  }

  Widget _defaultMapCanvas(
    BuildContext context, {
    required LocationResult origin,
    required double radiusKm,
    required List<DestinationSummary> destinations,
    required String? selectedDestinationId,
    required ValueChanged<DestinationSummary> onSelectDestination,
    required void Function(double lat, double lng) onSearchThisArea,
  }) {
    return MapLibreCanvas(
      origin: origin,
      radiusKm: radiusKm,
      destinations: destinations,
      selectedDestinationId: selectedDestinationId,
      onSelectDestination: onSelectDestination,
      onSearchThisArea: onSearchThisArea,
    );
  }

  @override
  Widget build(BuildContext context) {
    final provider = context.watch<DiscoveryProvider>();
    final response = provider.searchResponse;
    final results = response?.results ?? const <DestinationSummary>[];

    DestinationSummary? selectedDestination;
    if (_selectedDestinationId != null) {
      for (final item in results) {
        if (item.id == _selectedDestinationId) {
          selectedDestination = item;
          break;
        }
      }
    }

    final builder = widget.mapCanvasBuilder ?? _defaultMapCanvas;

    return Column(
      children: [
        // Top Filter Summary & List View Bar
        Container(
          width: double.infinity,
          padding: const EdgeInsets.fromLTRB(12, 8, 12, 8),
          decoration: const BoxDecoration(
            color: Colors.white,
            border: Border(bottom: BorderSide(color: Color(0xFFE2E8F0))),
          ),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Row(
                children: [
                  ActionChip(
                    key: const Key('map_filters_button'),
                    avatar: const Icon(Icons.tune, size: 16),
                    label: const Text('Filters'),
                    onPressed: _openFilters,
                  ),
                  const SizedBox(width: 8),
                  OutlinedButton.icon(
                    key: const Key('map_to_list_button'),
                    onPressed: () => provider.setActiveTab(DiscoveryTab.home),
                    icon: const Icon(Icons.view_list_outlined, size: 16),
                    label: const Text('List View'),
                  ),
                  const Spacer(),
                  Semantics(
                    button: true,
                    label: 'Open accessible list of mapped places',
                    child: IconButton(
                      key: const Key('accessible_list_alternative_button'),
                      tooltip: 'List Alternative',
                      onPressed: () => _openAccessibleListAlternative(results),
                      icon: const Icon(Icons.accessibility_new_outlined),
                    ),
                  ),
                ],
              ),
              const SizedBox(height: 6),
              SingleChildScrollView(
                scrollDirection: Axis.horizontal,
                child: Row(
                  children: [
                    _MiniPill(label: 'Radius: ${provider.radiusKm.round()} km'),
                    const SizedBox(width: 6),
                    _MiniPill(label: provider.travelMode.apiValue),
                    if (provider.maxTravelMinutes != null) ...[
                      const SizedBox(width: 6),
                      _MiniPill(label: 'Max ${provider.maxTravelMinutes!.round()} min'),
                    ],
                    const SizedBox(width: 6),
                    _MiniPill(label: 'Fee: ${provider.feeType.apiValue}'),
                    if (provider.selectedCategorySlugs.isNotEmpty) ...[
                      const SizedBox(width: 6),
                      _MiniPill(
                        label: '${provider.selectedCategorySlugs.length} categories',
                      ),
                    ],
                  ],
                ),
              ),
            ],
          ),
        ),

        // Map Canvas + Overlays + Preview Card
        Expanded(
          child: Stack(
            children: [
              Positioned.fill(
                child: builder(
                  context,
                  origin: provider.activeLocation,
                  radiusKm: provider.radiusKm,
                  destinations: results,
                  selectedDestinationId: selectedDestination?.id,
                  onSelectDestination: (dest) {
                    setState(() => _selectedDestinationId = dest.id);
                  },
                  onSearchThisArea: _handleSearchThisArea,
                ),
              ),

              if (provider.isSearching)
                const Positioned(
                  top: 0,
                  left: 0,
                  right: 0,
                  child: LinearProgressIndicator(),
                ),

              // Routing unavailable / partial banner
              if (response != null &&
                  response.completeness != SearchCompleteness.complete)
                Positioned(
                  top: 12,
                  left: 12,
                  right: 12,
                  child: Material(
                    elevation: 2,
                    borderRadius: BorderRadius.circular(12),
                    color: const Color(0xFFFFFBEB),
                    child: Container(
                      key: const Key('map_routing_banner'),
                      padding: const EdgeInsets.symmetric(
                        horizontal: 12,
                        vertical: 10,
                      ),
                      decoration: BoxDecoration(
                        borderRadius: BorderRadius.circular(12),
                        border: Border.all(color: const Color(0xFFFDE68A)),
                      ),
                      child: Row(
                        children: [
                          const Icon(
                            Icons.warning_amber_rounded,
                            size: 18,
                            color: Color(0xFFB45309),
                          ),
                          const SizedBox(width: 8),
                          Expanded(
                            child: Text(
                              response.completeness ==
                                      SearchCompleteness.unavailable
                                  ? 'Live travel times are temporarily unavailable.'
                                  : 'Some travel times could not be computed.',
                              style: const TextStyle(
                                fontSize: 12,
                                fontWeight: FontWeight.w600,
                                color: Color(0xFF92400E),
                              ),
                            ),
                          ),
                          TextButton(
                            key: const Key('map_routing_retry_button'),
                            onPressed: () => provider.runSearch(),
                            child: const Text('Retry'),
                          ),
                        ],
                      ),
                    ),
                  ),
                ),

              // Empty results banner
              if (response != null && response.results.isEmpty)
                Positioned(
                  bottom: 84,
                  left: 16,
                  right: 16,
                  child: Material(
                    elevation: 3,
                    borderRadius: BorderRadius.circular(12),
                    color: Colors.white,
                    child: Padding(
                      key: const Key('map_empty_banner'),
                      padding: const EdgeInsets.all(14),
                      child: Row(
                        children: [
                          const Expanded(
                            child: Text(
                              'No verified destinations match all active filters in this area.',
                              style: TextStyle(fontSize: 13),
                            ),
                          ),
                          const SizedBox(width: 8),
                          FilledButton(
                            onPressed: _openFilters,
                            child: const Text('Filters'),
                          ),
                        ],
                      ),
                    ),
                  ),
                ),

              // Floating Destination Preview Card when a marker is tapped
              if (selectedDestination != null)
                Positioned(
                  left: 12,
                  right: 12,
                  bottom: 80,
                  child: _DestinationPreviewCard(
                    destination: selectedDestination,
                    onClose: () => setState(() => _selectedDestinationId = null),
                    onViewDetails: widget.onViewDetails != null
                        ? () => widget.onViewDetails!(selectedDestination!)
                        : () {
                            Navigator.of(context).push(
                              MaterialPageRoute<void>(
                                builder: (_) => DestinationDetailScreen(
                                  destinationId: selectedDestination!.id,
                                  summary: selectedDestination,
                                  onLaunchUrl: widget.onLaunchUrl,
                                ),
                              ),
                            );
                          },
                  ),
                ),
            ],
          ),
        ),
      ],
    );
  }
}

class _MiniPill extends StatelessWidget {
  const _MiniPill({required this.label});

  final String label;

  @override
  Widget build(BuildContext context) {
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 3),
      decoration: BoxDecoration(
        color: const Color(0xFFF1F5F9),
        borderRadius: BorderRadius.circular(10),
      ),
      child: Text(
        label,
        style: const TextStyle(
          fontSize: 11,
          fontWeight: FontWeight.w500,
          color: Color(0xFF334155),
        ),
      ),
    );
  }
}

class _DestinationPreviewCard extends StatelessWidget {
  const _DestinationPreviewCard({
    required this.destination,
    required this.onClose,
    required this.onViewDetails,
  });

  final DestinationSummary destination;
  final VoidCallback onClose;
  final VoidCallback onViewDetails;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final travelText = destination.travelMinutes != null
        ? 'Est. ${destination.travelMinutes!.round()} min · ${destination.travelMode.apiValue}'
        : 'Travel time unavailable';

    final String feeLabel;
    final Color feeBg;
    final Color feeFg;
    switch (destination.feeStatus) {
      case FeeStatus.free:
        feeLabel = 'Free';
        feeBg = AppTheme.freeBadgeBg;
        feeFg = AppTheme.freeBadgeFg;
      case FeeStatus.paid:
        feeLabel = destination.feeAmountLkr != null
            ? 'Paid · LKR ${destination.feeAmountLkr!.round()}'
            : 'Paid';
        feeBg = AppTheme.paidBadgeBg;
        feeFg = AppTheme.paidBadgeFg;
      case FeeStatus.unknown:
        feeLabel = 'Unknown';
        feeBg = AppTheme.unknownBadgeBg;
        feeFg = AppTheme.unknownBadgeFg;
    }

    return Material(
      key: const Key('map_preview_card'),
      elevation: 6,
      borderRadius: BorderRadius.circular(16),
      color: Colors.white,
      child: Padding(
        padding: const EdgeInsets.all(14),
        child: Column(
          mainAxisSize: MainAxisSize.min,
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Row(
              children: [
                Expanded(
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Text(destination.name, style: theme.textTheme.titleMedium),
                      Text(destination.district, style: theme.textTheme.bodySmall),
                    ],
                  ),
                ),
                Container(
                  padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 4),
                  decoration: BoxDecoration(
                    color: feeBg,
                    borderRadius: BorderRadius.circular(12),
                  ),
                  child: Text(
                    feeLabel,
                    style: TextStyle(
                      fontSize: 11,
                      fontWeight: FontWeight.w600,
                      color: feeFg,
                    ),
                  ),
                ),
                IconButton(
                  tooltip: 'Close preview',
                  onPressed: onClose,
                  icon: const Icon(Icons.close, size: 18),
                ),
              ],
            ),
            const SizedBox(height: 6),
            Text(
              '${destination.distanceKm.toStringAsFixed(1)} km · $travelText',
              style: theme.textTheme.bodyMedium?.copyWith(
                fontWeight: FontWeight.w600,
              ),
            ),
            if (destination.matchReasons.isNotEmpty) ...[
              const SizedBox(height: 8),
              Wrap(
                spacing: 6,
                runSpacing: 4,
                children: destination.matchReasons
                    .map(
                      (reason) => Container(
                        padding: const EdgeInsets.symmetric(
                          horizontal: 8,
                          vertical: 3,
                        ),
                        decoration: BoxDecoration(
                          color: const Color(0xFFF0F9FF),
                          borderRadius: BorderRadius.circular(8),
                        ),
                        child: Text(
                          reason,
                          style: const TextStyle(
                            fontSize: 11,
                            color: Color(0xFF0C4A6E),
                          ),
                        ),
                      ),
                    )
                    .toList(growable: false),
              ),
            ],
            const SizedBox(height: 10),
            SizedBox(
              width: double.infinity,
              child: FilledButton(
                key: const Key('map_preview_view_details_button'),
                onPressed: onViewDetails,
                child: const Text('View Details'),
              ),
            ),
          ],
        ),
      ),
    );
  }
}
