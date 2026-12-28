import 'package:material_ui/material_ui.dart';
import 'package:provider/provider.dart';
import 'package:travel_mate/core/theme.dart';
import 'package:travel_mate/data/models.dart';
import 'package:travel_mate/state/discovery_provider.dart';
import 'package:url_launcher/url_launcher.dart';

typedef LaunchUrlCallback = Future<bool> Function(Uri uri);

class DestinationDetailScreen extends StatefulWidget {
  const DestinationDetailScreen({
    super.key,
    required this.destinationId,
    this.summary,
    this.onLaunchUrl,
  });

  final String destinationId;
  final DestinationSummary? summary;
  final LaunchUrlCallback? onLaunchUrl;

  @override
  State<DestinationDetailScreen> createState() =>
      _DestinationDetailScreenState();
}

class _DestinationDetailScreenState extends State<DestinationDetailScreen> {
  DestinationDetail? _detail;
  bool _isLoading = true;
  String? _errorMessage;
  bool _isNotFound = false;

  @override
  void initState() {
    super.initState();
    _loadDetail();
  }

  Future<void> _loadDetail() async {
    setState(() {
      _isLoading = true;
      _errorMessage = null;
      _isNotFound = false;
    });

    try {
      final apiClient = context.read<DiscoveryProvider>().apiClient;
      final detail = await apiClient.fetchDestinationDetail(
        widget.destinationId,
      );
      if (!mounted) {
        return;
      }
      setState(() {
        _detail = detail;
        _isLoading = false;
      });
    } on ApiError catch (err) {
      if (!mounted) {
        return;
      }
      setState(() {
        _isNotFound = err.statusCode == 404;
        _errorMessage = '${err.errorCode}: ${err.message}';
        _isLoading = false;
      });
    } catch (_) {
      if (!mounted) {
        return;
      }
      setState(() {
        _errorMessage = 'Unable to load destination details right now.';
        _isLoading = false;
      });
    }
  }

  Future<void> _openDirections(DestinationDetail detail) async {
    final uri = Uri.parse(
      'https://www.google.com/maps/dir/?api=1&destination='
      '${detail.latitude},${detail.longitude}',
    );
    final launcher = widget.onLaunchUrl ??
        (Uri target) => launchUrl(target, mode: LaunchMode.externalApplication);

    final launched = await launcher(uri);
    if (!launched && mounted) {
      ScaffoldMessenger.of(context)
        ..hideCurrentSnackBar()
        ..showSnackBar(
          const SnackBar(
            content: Text('Could not open external maps application.'),
          ),
        );
    }
  }

  String _formatDate(DateTime? dt) {
    if (dt == null) {
      return 'Not verified';
    }
    final utc = dt.toUtc();
    final y = utc.year.toString().padLeft(4, '0');
    final m = utc.month.toString().padLeft(2, '0');
    final d = utc.day.toString().padLeft(2, '0');
    return '$y-$m-$d';
  }

  String _formatFee(FeeStatus status, double? amountLkr) {
    switch (status) {
      case FeeStatus.free:
        return 'Free';
      case FeeStatus.paid:
        return amountLkr != null
            ? 'Paid · LKR ${amountLkr.round()}'
            : 'Paid (amount unconfirmed)';
      case FeeStatus.unknown:
        return 'Unknown';
    }
  }

  String _formatStructuredJson(Map<String, dynamic>? data) {
    if (data == null || data.isEmpty) {
      return 'Not verified';
    }
    if (data['notes'] is String && (data['notes'] as String).trim().isNotEmpty) {
      return (data['notes'] as String).trim();
    }
    return data.entries.map((e) => '${e.key}: ${e.value}').join(', ');
  }

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);

    return Scaffold(
      appBar: AppBar(
        title: Text(_detail?.name ?? widget.summary?.name ?? 'Destination Details'),
      ),
      body: SafeArea(
        child: _isLoading
            ? const Center(
                key: Key('detail_loading_indicator'),
                child: CircularProgressIndicator(),
              )
            : _errorMessage != null
                ? _buildErrorState(theme)
                : _buildDetailBody(theme, _detail!),
      ),
    );
  }

  Widget _buildErrorState(ThemeData theme) {
    return Center(
      child: Padding(
        padding: const EdgeInsets.all(24),
        child: Column(
          key: const Key('detail_error_state'),
          mainAxisSize: MainAxisSize.min,
          children: [
            Icon(
              _isNotFound ? Icons.location_off_outlined : Icons.error_outline,
              size: 48,
              color: const Color(0xFFBE123C),
            ),
            const SizedBox(height: 12),
            Text(
              _isNotFound ? 'Destination not found' : 'Could not load destination',
              style: theme.textTheme.titleMedium,
            ),
            const SizedBox(height: 6),
            Text(
              _errorMessage!,
              textAlign: TextAlign.center,
              style: theme.textTheme.bodySmall,
            ),
            const SizedBox(height: 16),
            FilledButton.icon(
              key: const Key('detail_retry_button'),
              onPressed: _loadDetail,
              icon: const Icon(Icons.refresh, size: 18),
              label: const Text('Retry'),
            ),
          ],
        ),
      ),
    );
  }

  Widget _buildDetailBody(ThemeData theme, DestinationDetail detail) {
    final summary = widget.summary;
    final facilitiesText =
        (detail.facilities != null && detail.facilities!.isNotEmpty)
            ? detail.facilities!.join(', ')
            : 'Not verified';

    return ListView(
      padding: const EdgeInsets.fromLTRB(16, 12, 16, 32),
      children: [
        // Photo banner / carousel or clean neutral placeholder
        if (detail.photos.isNotEmpty)
          SizedBox(
            height: 200,
            child: ListView.separated(
              scrollDirection: Axis.horizontal,
              itemCount: detail.photos.length,
              separatorBuilder: (_, _) => const SizedBox(width: 12),
              itemBuilder: (_, index) {
                final photo = detail.photos[index];
                return Container(
                  width: 300,
                  decoration: BoxDecoration(
                    color: const Color(0xFFE2E8F0),
                    borderRadius: BorderRadius.circular(14),
                  ),
                  clipBehavior: Clip.antiAlias,
                  child: Stack(
                    fit: StackFit.expand,
                    children: [
                      if (photo.sourceUrl != null && photo.sourceUrl!.isNotEmpty)
                        Image.network(
                          photo.sourceUrl!,
                          fit: BoxFit.cover,
                          errorBuilder: (_, _, _) => const Center(
                            child: Icon(
                              Icons.photo_outlined,
                              size: 42,
                              color: AppTheme.textSecondary,
                            ),
                          ),
                        )
                      else
                        const Center(
                          child: Icon(
                            Icons.photo_outlined,
                            size: 42,
                            color: AppTheme.textSecondary,
                          ),
                        ),
                      Positioned(
                        left: 0,
                        right: 0,
                        bottom: 0,
                        child: Container(
                          color: Colors.black54,
                          padding: const EdgeInsets.symmetric(
                            horizontal: 10,
                            vertical: 6,
                          ),
                          child: Text(
                            '${photo.attribution ?? 'Source photo'} · ${photo.license}',
                            style: const TextStyle(
                              fontSize: 11,
                              color: Colors.white,
                            ),
                            maxLines: 1,
                            overflow: TextOverflow.ellipsis,
                          ),
                        ),
                      ),
                    ],
                  ),
                );
              },
            ),
          )
        else
          Container(
            height: 120,
            decoration: BoxDecoration(
              color: const Color(0xFFE2E8F0),
              borderRadius: BorderRadius.circular(14),
            ),
            child: const Center(
              child: Column(
                mainAxisSize: MainAxisSize.min,
                children: [
                  Icon(
                    Icons.landscape_outlined,
                    size: 36,
                    color: AppTheme.textSecondary,
                  ),
                  SizedBox(height: 6),
                  Text(
                    'No verified photos available',
                    style: TextStyle(fontSize: 12, color: AppTheme.textSecondary),
                  ),
                ],
              ),
            ),
          ),

        const SizedBox(height: 16),

        // Name & District
        Text(detail.name, style: theme.textTheme.headlineSmall),
        const SizedBox(height: 4),
        Text(
          '${detail.district} District · '
          '${detail.latitude.toStringAsFixed(4)}, ${detail.longitude.toStringAsFixed(4)}',
          style: theme.textTheme.bodySmall,
        ),

        if (detail.categories.isNotEmpty) ...[
          const SizedBox(height: 10),
          Wrap(
            spacing: 6,
            runSpacing: 6,
            children: detail.categories
                .map((cat) => Chip(label: Text(cat.name)))
                .toList(growable: false),
          ),
        ],

        // Distance & Travel Time from Search Summary
        if (summary != null) ...[
          const SizedBox(height: 12),
          Container(
            padding: const EdgeInsets.all(12),
            decoration: BoxDecoration(
              color: const Color(0xFFF0F9FF),
              borderRadius: BorderRadius.circular(12),
              border: Border.all(color: const Color(0xFFBAE6FD)),
            ),
            child: Row(
              children: [
                Icon(Icons.directions, color: theme.colorScheme.primary),
                const SizedBox(width: 10),
                Expanded(
                  child: Text(
                    summary.travelMinutes != null
                        ? '${summary.distanceKm.toStringAsFixed(1)} km · '
                            'Est. ${summary.travelMinutes!.round()} min '
                            '(${summary.travelMode.apiValue})'
                        : '${summary.distanceKm.toStringAsFixed(1)} km · Travel time unavailable',
                    style: theme.textTheme.bodyMedium?.copyWith(
                      fontWeight: FontWeight.w600,
                    ),
                  ),
                ),
              ],
            ),
          ),
        ],

        const SizedBox(height: 16),

        // Description
        Text('About', style: theme.textTheme.titleMedium),
        const SizedBox(height: 6),
        Text(
          (detail.description != null && detail.description!.trim().isNotEmpty)
              ? detail.description!
              : 'No description available',
          style: theme.textTheme.bodyMedium,
        ),

        const SizedBox(height: 20),

        // Practical Information (Honest Unknowns)
        Text('Practical Information', style: theme.textTheme.titleMedium),
        const SizedBox(height: 10),
        _InfoRow(
          label: 'Entrance Fee',
          value: _formatFee(detail.feeStatus, detail.feeAmountLkr),
        ),
        _InfoRow(
          label: 'Opening Hours',
          value: _formatStructuredJson(detail.openingHours),
        ),
        _InfoRow(
          label: 'Facilities',
          value: facilitiesText,
        ),
        _InfoRow(
          label: 'Accessibility',
          value: _formatStructuredJson(detail.accessibility),
        ),
        if (detail.seasonalInfo != null && detail.seasonalInfo!.trim().isNotEmpty)
          _InfoRow(
            label: 'Seasonal & Safety Notices',
            value: detail.seasonalInfo!,
          ),
        if (detail.contactInfo != null && detail.contactInfo!.trim().isNotEmpty)
          _InfoRow(
            label: 'Contact Info',
            value: detail.contactInfo!,
          ),

        const SizedBox(height: 20),

        // Source & Verification Section
        Container(
          key: const Key('detail_verification_section'),
          padding: const EdgeInsets.all(14),
          decoration: BoxDecoration(
            color: Colors.white,
            borderRadius: BorderRadius.circular(12),
            border: Border.all(color: const Color(0xFFE2E8F0)),
          ),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Text('Source & Verification', style: theme.textTheme.titleMedium),
              const SizedBox(height: 6),
              Text(
                detail.verifiedAt != null
                    ? 'Last verified: ${_formatDate(detail.verifiedAt)}'
                    : 'Not verified',
                style: theme.textTheme.bodyMedium?.copyWith(
                  fontWeight: FontWeight.w600,
                ),
              ),
              const SizedBox(height: 8),
              if (detail.sources.isEmpty)
                Text('No source records attached.', style: theme.textTheme.bodySmall)
              else
                for (final src in detail.sources)
                  Padding(
                    padding: const EdgeInsets.only(bottom: 4),
                    child: Text(
                      '${src.sourceName} (${src.license})'
                      '${src.sourceUrl != null ? ' · ${src.sourceUrl}' : ''}',
                      style: theme.textTheme.bodySmall,
                    ),
                  ),
            ],
          ),
        ),

        const SizedBox(height: 20),

        // Get Directions Button
        SizedBox(
          width: double.infinity,
          child: FilledButton.icon(
            key: const Key('get_directions_button'),
            onPressed: () => _openDirections(detail),
            icon: const Icon(Icons.directions),
            label: const Text('Get Directions'),
          ),
        ),
      ],
    );
  }
}

class _InfoRow extends StatelessWidget {
  const _InfoRow({required this.label, required this.value});

  final String label;
  final String value;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    return Padding(
      padding: const EdgeInsets.only(bottom: 10),
      child: Row(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          SizedBox(
            width: 130,
            child: Text(
              label,
              style: theme.textTheme.bodySmall?.copyWith(
                fontWeight: FontWeight.w600,
              ),
            ),
          ),
          Expanded(
            child: Text(value, style: theme.textTheme.bodyMedium),
          ),
        ],
      ),
    );
  }
}
