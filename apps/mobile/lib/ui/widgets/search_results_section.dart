import 'package:material_ui/material_ui.dart';
import 'package:provider/provider.dart';
import 'package:travel_mate/data/models.dart';
import 'package:travel_mate/state/discovery_provider.dart';
import 'package:travel_mate/ui/widgets/destination_card.dart';

class SearchResultsSection extends StatelessWidget {
  const SearchResultsSection({
    super.key,
    required this.onAdjustFilters,
    this.onSelectDestination,
  });

  final VoidCallback onAdjustFilters;
  final ValueChanged<DestinationSummary>? onSelectDestination;

  static const List<String> _fallbackSuggestions = [
    'Try increasing your search radius.',
    'Try increasing your maximum travel time or switching travel mode.',
    'Try setting entrance fee filter to Both.',
  ];

  @override
  Widget build(BuildContext context) {
    final provider = context.watch<DiscoveryProvider>();
    final theme = Theme.of(context);

    // 1. Loading state
    if (provider.isSearching) {
      return Column(
        key: const Key('search_loading_skeleton'),
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          const LinearProgressIndicator(),
          const SizedBox(height: 12),
          Text('Searching verified destinations...', style: theme.textTheme.bodySmall),
          const SizedBox(height: 10),
          for (var i = 0; i < 3; i++) const _SkeletonCard(),
        ],
      );
    }

    // 2. Server / network error state
    if (provider.searchError != null) {
      return Container(
        key: const Key('search_error_card'),
        padding: const EdgeInsets.all(16),
        decoration: BoxDecoration(
          color: const Color(0xFFFFF1F2),
          borderRadius: BorderRadius.circular(14),
          border: Border.all(color: const Color(0xFFFECDD3)),
        ),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            const Row(
              children: [
                Icon(Icons.error_outline, color: Color(0xFFBE123C)),
                SizedBox(width: 8),
                Text(
                  'Search failed',
                  style: TextStyle(
                    fontSize: 15,
                    fontWeight: FontWeight.w600,
                    color: Color(0xFF9F1239),
                  ),
                ),
              ],
            ),
            const SizedBox(height: 6),
            Text(
              provider.searchError!,
              style: const TextStyle(fontSize: 13, color: Color(0xFF9F1239)),
            ),
            const SizedBox(height: 12),
            FilledButton.icon(
              key: const Key('search_error_retry_button'),
              onPressed: () => provider.runSearch(),
              icon: const Icon(Icons.refresh, size: 18),
              label: const Text('Retry'),
            ),
          ],
        ),
      );
    }

    final response = provider.searchResponse;
    if (response == null) {
      return const SizedBox.shrink();
    }

    final totalLabel = response.total == 1
        ? '1 matching place'
        : '${response.total} matching places';

    final suggestions =
        (response.suggestions != null && response.suggestions!.isNotEmpty)
            ? response.suggestions!
            : _fallbackSuggestions;

    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        // Results Header + Map View Toggle
        Row(
          mainAxisAlignment: MainAxisAlignment.spaceBetween,
          children: [
            Text(
              totalLabel,
              key: const Key('results_count_header'),
              style: theme.textTheme.titleMedium,
            ),
            OutlinedButton.icon(
              key: const Key('results_map_toggle_button'),
              onPressed: () => provider.setActiveTab(DiscoveryTab.exploreMap),
              icon: const Icon(Icons.map_outlined, size: 16),
              label: const Text('Map View'),
            ),
          ],
        ),
        const SizedBox(height: 10),

        // Routing Unavailable / Partial Banner
        if (response.completeness != SearchCompleteness.complete) ...[
          Container(
            key: const Key('routing_status_banner'),
            padding: const EdgeInsets.all(12),
            decoration: BoxDecoration(
              color: const Color(0xFFFFFBEB),
              borderRadius: BorderRadius.circular(12),
              border: Border.all(color: const Color(0xFFFDE68A)),
            ),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Row(
                  children: [
                    const Icon(
                      Icons.warning_amber_rounded,
                      size: 18,
                      color: Color(0xFFB45309),
                    ),
                    const SizedBox(width: 8),
                    Expanded(
                      child: Text(
                        response.completeness == SearchCompleteness.unavailable
                            ? 'Live travel times are temporarily unavailable'
                            : 'Some travel times could not be computed',
                        style: const TextStyle(
                          fontSize: 13,
                          fontWeight: FontWeight.w600,
                          color: Color(0xFF92400E),
                        ),
                      ),
                    ),
                  ],
                ),
                const SizedBox(height: 4),
                Text(
                  response.routingError ??
                      'Route estimates are not fabricated when the routing service is unavailable.',
                  style: const TextStyle(fontSize: 12, color: Color(0xFF92400E)),
                ),
                const SizedBox(height: 8),
                TextButton.icon(
                  key: const Key('routing_retry_button'),
                  onPressed: () => provider.runSearch(),
                  icon: const Icon(Icons.refresh, size: 16),
                  label: const Text('Retry'),
                ),
              ],
            ),
          ),
          const SizedBox(height: 12),
        ],

        // Empty results state
        if (response.results.isEmpty)
          Container(
            key: const Key('empty_results_card'),
            width: double.infinity,
            padding: const EdgeInsets.all(16),
            decoration: BoxDecoration(
              color: Colors.white,
              borderRadius: BorderRadius.circular(14),
              border: Border.all(color: const Color(0xFFE2E8F0)),
            ),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(
                  'No verified destinations match all active filters',
                  style: theme.textTheme.titleMedium,
                ),
                const SizedBox(height: 6),
                Text(
                  'Your filters are strictly applied and never silently relaxed. Try one of these options:',
                  style: theme.textTheme.bodySmall,
                ),
                const SizedBox(height: 10),
                for (final suggestion in suggestions)
                  Padding(
                    padding: const EdgeInsets.only(bottom: 4),
                    child: Row(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        const Text('• ', style: TextStyle(fontWeight: FontWeight.bold)),
                        Expanded(
                          child: Text(suggestion, style: theme.textTheme.bodyMedium),
                        ),
                      ],
                    ),
                  ),
                const SizedBox(height: 12),
                FilledButton.icon(
                  key: const Key('empty_adjust_filters_button'),
                  onPressed: onAdjustFilters,
                  icon: const Icon(Icons.tune, size: 18),
                  label: const Text('Adjust Filters'),
                ),
              ],
            ),
          )
        else
          Column(
            children: response.results
                .map(
                  (item) => Padding(
                    padding: const EdgeInsets.only(bottom: 10),
                    child: DestinationCard(
                      destination: item,
                      onTap: onSelectDestination != null
                          ? () => onSelectDestination!(item)
                          : null,
                    ),
                  ),
                )
                .toList(growable: false),
          ),
      ],
    );
  }
}

class _SkeletonCard extends StatelessWidget {
  const _SkeletonCard();

  @override
  Widget build(BuildContext context) {
    return Container(
      margin: const EdgeInsets.only(bottom: 10),
      padding: const EdgeInsets.all(14),
      decoration: BoxDecoration(
        color: Colors.white,
        borderRadius: BorderRadius.circular(14),
        border: Border.all(color: const Color(0xFFE2E8F0)),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Container(
            height: 16,
            width: 180,
            decoration: BoxDecoration(
              color: const Color(0xFFE2E8F0),
              borderRadius: BorderRadius.circular(6),
            ),
          ),
          const SizedBox(height: 8),
          Container(
            height: 12,
            width: 110,
            decoration: BoxDecoration(
              color: const Color(0xFFF1F5F9),
              borderRadius: BorderRadius.circular(6),
            ),
          ),
          const SizedBox(height: 12),
          Container(
            height: 12,
            width: 240,
            decoration: BoxDecoration(
              color: const Color(0xFFF1F5F9),
              borderRadius: BorderRadius.circular(6),
            ),
          ),
        ],
      ),
    );
  }
}
