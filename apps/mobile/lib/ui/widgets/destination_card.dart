import 'package:material_ui/material_ui.dart';
import 'package:travel_mate/core/theme.dart';
import 'package:travel_mate/data/models.dart';

class DestinationCard extends StatelessWidget {
  const DestinationCard({
    super.key,
    required this.destination,
    this.onTap,
  });

  final DestinationSummary destination;
  final VoidCallback? onTap;

  String _formatCategory(String slug) {
    return slug
        .split('-')
        .where((part) => part.isNotEmpty)
        .map((part) => '${part[0].toUpperCase()}${part.substring(1)}')
        .join(' ');
  }

  String _formatVerifiedDate(DateTime? verifiedAt) {
    if (verifiedAt == null) {
      return 'Not verified';
    }
    final utc = verifiedAt.toUtc();
    final y = utc.year.toString().padLeft(4, '0');
    final m = utc.month.toString().padLeft(2, '0');
    final d = utc.day.toString().padLeft(2, '0');
    return 'Verified: $y-$m-$d';
  }

  IconData _travelModeIcon(TravelMode mode) {
    switch (mode) {
      case TravelMode.walking:
        return Icons.directions_walk;
      case TravelMode.driving:
        return Icons.directions_car;
      case TravelMode.cycling:
        return Icons.directions_bike;
    }
  }

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final travelLabel = destination.travelMinutes != null
        ? 'Est. ${destination.travelMinutes!.round()} min · ${destination.travelMode.apiValue}'
        : 'Travel time unavailable';

    return Card(
      key: Key('destination_card_${destination.id}'),
      elevation: 0,
      color: Colors.white,
      shape: RoundedRectangleBorder(
        borderRadius: BorderRadius.circular(14),
        side: const BorderSide(color: Color(0xFFE2E8F0)),
      ),
      child: InkWell(
        onTap: onTap,
        borderRadius: BorderRadius.circular(14),
        child: Padding(
          padding: const EdgeInsets.all(14),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              // Header: Name, District, and Honest Fee Badge
              Row(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Expanded(
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Text(
                          destination.name,
                          style: theme.textTheme.titleMedium,
                        ),
                        const SizedBox(height: 2),
                        Text(
                          destination.district,
                          style: theme.textTheme.bodySmall,
                        ),
                      ],
                    ),
                  ),
                  const SizedBox(width: 8),
                  _FeeBadge(
                    feeStatus: destination.feeStatus,
                    feeAmountLkr: destination.feeAmountLkr,
                  ),
                ],
              ),

              // Primary categories
              if (destination.categories.isNotEmpty) ...[
                const SizedBox(height: 8),
                Wrap(
                  spacing: 6,
                  runSpacing: 4,
                  children: destination.categories.take(3).map((slug) {
                    return Container(
                      padding: const EdgeInsets.symmetric(
                        horizontal: 8,
                        vertical: 3,
                      ),
                      decoration: BoxDecoration(
                        color: const Color(0xFFF1F5F9),
                        borderRadius: BorderRadius.circular(6),
                      ),
                      child: Text(
                        _formatCategory(slug),
                        style: const TextStyle(
                          fontSize: 11,
                          fontWeight: FontWeight.w500,
                          color: Color(0xFF334155),
                        ),
                      ),
                    );
                  }).toList(growable: false),
                ),
              ],

              const SizedBox(height: 10),

              // Distance & Estimated Travel Time row
              Wrap(
                spacing: 14,
                runSpacing: 6,
                children: [
                  Row(
                    mainAxisSize: MainAxisSize.min,
                    children: [
                      const Icon(
                        Icons.straighten,
                        size: 16,
                        color: AppTheme.textSecondary,
                      ),
                      const SizedBox(width: 4),
                      Text(
                        '${destination.distanceKm.toStringAsFixed(1)} km',
                        style: theme.textTheme.bodyMedium?.copyWith(
                          fontWeight: FontWeight.w600,
                        ),
                      ),
                    ],
                  ),
                  Row(
                    mainAxisSize: MainAxisSize.min,
                    children: [
                      Icon(
                        destination.travelMinutes != null
                            ? _travelModeIcon(destination.travelMode)
                            : Icons.schedule,
                        size: 16,
                        color: destination.travelMinutes != null
                            ? theme.colorScheme.primary
                            : AppTheme.textSecondary,
                      ),
                      const SizedBox(width: 4),
                      Text(
                        travelLabel,
                        style: theme.textTheme.bodyMedium?.copyWith(
                          fontWeight: FontWeight.w500,
                          color: destination.travelMinutes != null
                              ? AppTheme.textPrimary
                              : AppTheme.textSecondary,
                        ),
                      ),
                    ],
                  ),
                ],
              ),

              // Explainable factual match_reasons chips
              if (destination.matchReasons.isNotEmpty) ...[
                const SizedBox(height: 10),
                Wrap(
                  spacing: 6,
                  runSpacing: 6,
                  children: destination.matchReasons.map((reason) {
                    return Container(
                      padding: const EdgeInsets.symmetric(
                        horizontal: 8,
                        vertical: 4,
                      ),
                      decoration: BoxDecoration(
                        color: const Color(0xFFF0F9FF),
                        borderRadius: BorderRadius.circular(8),
                        border: Border.all(color: const Color(0xFFBAE6FD)),
                      ),
                      child: Row(
                        mainAxisSize: MainAxisSize.min,
                        children: [
                          const Icon(
                            Icons.check_circle_outline,
                            size: 13,
                            color: Color(0xFF0369A1),
                          ),
                          const SizedBox(width: 4),
                          Flexible(
                            child: Text(
                              reason,
                              style: const TextStyle(
                                fontSize: 11,
                                color: Color(0xFF0C4A6E),
                              ),
                            ),
                          ),
                        ],
                      ),
                    );
                  }).toList(growable: false),
                ),
              ],

              const SizedBox(height: 10),

              // Subtle Verification Date Footer
              Row(
                mainAxisAlignment: MainAxisAlignment.spaceBetween,
                children: [
                  Row(
                    mainAxisSize: MainAxisSize.min,
                    children: [
                      Icon(
                        destination.verifiedAt != null
                            ? Icons.verified_user_outlined
                            : Icons.info_outline,
                        size: 14,
                        color: AppTheme.textSecondary,
                      ),
                      const SizedBox(width: 4),
                      Text(
                        _formatVerifiedDate(destination.verifiedAt),
                        style: theme.textTheme.bodySmall,
                      ),
                    ],
                  ),
                  if (onTap != null)
                    const Icon(
                      Icons.chevron_right,
                      size: 18,
                      color: AppTheme.textSecondary,
                    ),
                ],
              ),
            ],
          ),
        ),
      ),
    );
  }
}

class _FeeBadge extends StatelessWidget {
  const _FeeBadge({
    required this.feeStatus,
    required this.feeAmountLkr,
  });

  final FeeStatus feeStatus;
  final double? feeAmountLkr;

  @override
  Widget build(BuildContext context) {
    final Color bg;
    final Color fg;
    final IconData icon;
    final String label;

    switch (feeStatus) {
      case FeeStatus.free:
        bg = AppTheme.freeBadgeBg;
        fg = AppTheme.freeBadgeFg;
        icon = Icons.check_circle_outline;
        label = 'Free';
      case FeeStatus.paid:
        bg = AppTheme.paidBadgeBg;
        fg = AppTheme.paidBadgeFg;
        icon = Icons.payments_outlined;
        label = feeAmountLkr != null
            ? 'Paid · LKR ${feeAmountLkr!.round()}'
            : 'Paid';
      case FeeStatus.unknown:
        bg = AppTheme.unknownBadgeBg;
        fg = AppTheme.unknownBadgeFg;
        icon = Icons.help_outline;
        label = 'Unknown';
    }

    return Container(
      key: Key('fee_badge_${feeStatus.apiValue}'),
      padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 4),
      decoration: BoxDecoration(
        color: bg,
        borderRadius: BorderRadius.circular(12),
      ),
      child: Row(
        mainAxisSize: MainAxisSize.min,
        children: [
          Icon(icon, size: 13, color: fg),
          const SizedBox(width: 4),
          Text(
            label,
            style: TextStyle(
              fontSize: 12,
              fontWeight: FontWeight.w600,
              color: fg,
            ),
          ),
        ],
      ),
    );
  }
}
