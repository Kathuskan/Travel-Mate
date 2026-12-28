import 'package:material_ui/material_ui.dart';
import 'package:provider/provider.dart';
import 'package:travel_mate/state/discovery_provider.dart';

class AppShell extends StatefulWidget {
  const AppShell({super.key, this.autoLoadCategories = true});

  final bool autoLoadCategories;

  @override
  State<AppShell> createState() => _AppShellState();
}

class _AppShellState extends State<AppShell> {
  @override
  void initState() {
    super.initState();
    if (widget.autoLoadCategories) {
      WidgetsBinding.instance.addPostFrameCallback((_) {
        if (!mounted) {
          return;
        }
        context.read<DiscoveryProvider>().loadCategories();
      });
    }
  }

  @override
  Widget build(BuildContext context) {
    final provider = context.watch<DiscoveryProvider>();
    final selectedIndex = provider.activeTab == DiscoveryTab.home ? 0 : 1;

    return Scaffold(
      appBar: AppBar(
        title: const Text('Travel Mate'),
        actions: [
          IconButton(
            tooltip: 'Refresh categories',
            onPressed: provider.isLoadingCategories
                ? null
                : () => provider.loadCategories(),
            icon: const Icon(Icons.refresh),
          ),
        ],
      ),
      body: SafeArea(
        child: selectedIndex == 0
            ? const _HomePlaceholderView()
            : const _ExploreMapPlaceholderView(),
      ),
      floatingActionButton: Semantics(
        button: true,
        label: 'Explore Near Me',
        child: FloatingActionButton.extended(
          key: const Key('near_me_fab'),
          tooltip: 'Explore Near Me',
          onPressed: () {
            provider.triggerNearMe();
            ScaffoldMessenger.of(context)
              ..hideCurrentSnackBar()
              ..showSnackBar(
                SnackBar(
                  content: Text(
                    provider.nearMeStatusMessage ??
                        'Explore Near Me requested.',
                  ),
                ),
              );
          },
          icon: const Icon(Icons.my_location),
          label: const Text('Near Me'),
        ),
      ),
      bottomNavigationBar: NavigationBar(
        selectedIndex: selectedIndex,
        onDestinationSelected: (index) {
          provider.setActiveTab(
            index == 0 ? DiscoveryTab.home : DiscoveryTab.exploreMap,
          );
        },
        destinations: const [
          NavigationDestination(
            icon: Icon(Icons.home_outlined),
            selectedIcon: Icon(Icons.home),
            label: 'Home',
          ),
          NavigationDestination(
            icon: Icon(Icons.map_outlined),
            selectedIcon: Icon(Icons.map),
            label: 'Explore Map',
          ),
        ],
      ),
    );
  }
}

class _HomePlaceholderView extends StatelessWidget {
  const _HomePlaceholderView();

  @override
  Widget build(BuildContext context) {
    final provider = context.watch<DiscoveryProvider>();
    final theme = Theme.of(context);

    return ListView(
      padding: const EdgeInsets.fromLTRB(16, 16, 16, 96),
      children: [
        Text(
          'Discover Sri Lanka',
          style: theme.textTheme.headlineSmall,
        ),
        const SizedBox(height: 6),
        Text(
          'Verified destinations across Kandy, Nuwara Eliya, and Galle.',
          style: theme.textTheme.bodySmall,
        ),
        const SizedBox(height: 20),
        Text(
          'Categories',
          style: theme.textTheme.titleMedium,
        ),
        const SizedBox(height: 12),
        if (provider.isLoadingCategories)
          const Padding(
            padding: EdgeInsets.symmetric(vertical: 24),
            child: Center(child: CircularProgressIndicator()),
          )
        else if (provider.errorMessage != null)
          _ErrorBanner(
            message: provider.errorMessage!,
            onRetry: provider.loadCategories,
          )
        else if (provider.categories.isEmpty)
          Text(
            'No categories loaded yet.',
            style: theme.textTheme.bodySmall,
          )
        else
          Wrap(
            spacing: 8,
            runSpacing: 8,
            children: provider.categories
                .map(
                  (category) => Chip(
                    label: Text(category.name),
                  ),
                )
                .toList(growable: false),
          ),
      ],
    );
  }
}

class _ExploreMapPlaceholderView extends StatelessWidget {
  const _ExploreMapPlaceholderView();

  @override
  Widget build(BuildContext context) {
    final provider = context.watch<DiscoveryProvider>();
    final theme = Theme.of(context);

    return Center(
      child: Padding(
        padding: const EdgeInsets.all(24),
        child: Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            Icon(
              Icons.map_outlined,
              size: 48,
              color: theme.colorScheme.primary,
            ),
            const SizedBox(height: 12),
            Text(
              'Explore Map',
              style: theme.textTheme.headlineSmall,
            ),
            const SizedBox(height: 8),
            Text(
              provider.categories.isEmpty
                  ? 'Interactive MapLibre view will be wired in T-12.'
                  : '${provider.categories.length} categories ready for map discovery.',
              textAlign: TextAlign.center,
              style: theme.textTheme.bodySmall,
            ),
          ],
        ),
      ),
    );
  }
}

class _ErrorBanner extends StatelessWidget {
  const _ErrorBanner({required this.message, required this.onRetry});

  final String message;
  final VoidCallback onRetry;

  @override
  Widget build(BuildContext context) {
    return Container(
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
              message,
              style: const TextStyle(fontSize: 13, color: Color(0xFF9F1239)),
            ),
          ),
          TextButton(
            onPressed: onRetry,
            child: const Text('Retry'),
          ),
        ],
      ),
    );
  }
}
