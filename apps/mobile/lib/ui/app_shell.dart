import 'package:material_ui/material_ui.dart';
import 'package:provider/provider.dart';
import 'package:travel_mate/state/discovery_provider.dart';
import 'package:travel_mate/ui/screens/home_screen.dart';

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
            ? const HomeScreen()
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
