import React, { useRef, useEffect } from 'react';
import { StyleSheet, View, Text, ScrollView } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';
import { Fonts } from '@/constants/theme';
import { useResults, type EventResult, type OpeningHours } from '@/contexts/results-context';

/** Format an ISO datetime string to a human-friendly label */
function formatTime(iso: string | null | undefined): string {
  if (!iso) return '';
  try {
    const date = new Date(iso);
    const now = new Date();
    const diffMs = date.getTime() - now.getTime();
    const diffDays = Math.floor(diffMs / (1000 * 60 * 60 * 24));

    const timeStr = date.toLocaleTimeString([], { hour: 'numeric', minute: '2-digit' });

    if (diffDays < 0) return timeStr; // already passed, just show time
    if (diffDays === 0) return `Today, ${timeStr}`;
    if (diffDays === 1) return `Tomorrow, ${timeStr}`;
    const dayName = date.toLocaleDateString([], { weekday: 'short', month: 'short', day: 'numeric' });
    return `${dayName}, ${timeStr}`;
  } catch {
    return iso;
  }
}

/** Return today's hours text from the weekday_text array, e.g. "9:00 AM – 5:00 PM" */
function todaysHoursText(openingHours: OpeningHours): string | null {
  if (!openingHours?.weekday_text?.length) return null;
  // weekday_text[0] = Monday ... [6] = Sunday  (Google convention)
  const jsDay = new Date().getDay(); // 0=Sun, 1=Mon
  const idx = jsDay === 0 ? 6 : jsDay - 1; // map to 0=Mon
  const line = openingHours.weekday_text[idx];
  if (!line) return null;
  // Strip the day prefix ("Monday: ") to just show the hours
  const colonIdx = line.indexOf(':');
  return colonIdx >= 0 ? line.slice(colonIdx + 1).trim() : line;
}

export default function ResultsScreen() {
  const insets = useSafeAreaInsets();
  const { results, searchTags } = useResults();
  const scrollRef = useRef<ScrollView>(null);

  // Scroll to top whenever results change
  useEffect(() => {
    scrollRef.current?.scrollTo({ y: 0, animated: false });
  }, [results]);

  const hasResults = results.length > 0;

  return (
    <View style={[styles.container, { paddingTop: insets.top }]}>
      <View style={styles.header}>
        <Text style={styles.headerTitle}>Results</Text>
        <Text style={styles.headerSub}>
          {hasResults
            ? `${results.length} thing${results.length !== 1 ? 's' : ''} to do nearby`
            : "Here's what's happening nearby"}
        </Text>
        {searchTags.length > 0 && (
          <View style={styles.searchTagsRow}>
            {searchTags.map((tag) => (
              <View key={tag} style={styles.searchTagChip}>
                <Text style={styles.searchTagText}>{tag}</Text>
              </View>
            ))}
          </View>
        )}
      </View>

      <ScrollView
        ref={scrollRef}
        style={styles.list}
        contentContainerStyle={styles.listContent}
        showsVerticalScrollIndicator={false}
      >
        {!hasResults && (
          <View style={styles.emptyState}>
            <Text style={styles.emptyTitle}>Nothing yet</Text>
            <Text style={styles.emptySubtitle}>
              Go back and press "I'm Bored" to find things to do!
            </Text>
          </View>
        )}
        {results.map((item: EventResult) => {
          const isOpen = item.event.is_open;
          const hours = todaysHoursText(item.event.opening_hours);
          const isSentinel = item.event.start_local?.startsWith('2099');

          return (
          <View key={item.event_id} style={styles.card}>
            <View style={styles.cardHeader}>
              {isOpen === true && (
                <View style={[styles.badge, styles.openBadge]}>
                  <Text style={[styles.badgeText, styles.openBadgeText]}>Open Now</Text>
                </View>
              )}
              {isOpen === false && (
                <View style={[styles.badge, styles.closedBadge]}>
                  <Text style={[styles.badgeText, styles.closedBadgeText]}>Closed</Text>
                </View>
              )}
              {item.event.categories?.map((cat) => (
                <View key={cat} style={styles.badge}>
                  <Text style={styles.badgeText}>{cat}</Text>
                </View>
              ))}
            </View>
            <Text style={styles.cardTitle}>{item.event.title}</Text>
            {item.event.description ? (
              <Text style={styles.cardDescription} numberOfLines={3}>
                {item.event.description}
              </Text>
            ) : null}
            {item.why && item.why.length > 0 && (
              <View style={styles.whyContainer}>
                {item.why.map((reason, i) => (
                  <Text key={i} style={styles.whyText}>
                    {reason}
                  </Text>
                ))}
              </View>
            )}
            {hours ? (
              <Text style={styles.cardTime}>Today: {hours}</Text>
            ) : !isSentinel ? (
              <>
                {item.distance_km != null && (
                  <Text style={styles.cardDistance}>
                    {(item.distance_km * 0.621371).toFixed(1)} mi away
                  </Text>
                )}
                <Text style={styles.cardTime}>{formatTime(item.event.start_local)}</Text>
              </>
            ) : null}
          </View>
          );
        })}
      </ScrollView>
    </View>
  );
}

const styles = StyleSheet.create({
  container: {
    flex: 1,
    backgroundColor: '#F5F0EB',
  },
  header: {
    paddingHorizontal: 24,
    paddingTop: 12,
    paddingBottom: 16,
  },
  headerTitle: {
    fontSize: 34,
    fontWeight: '800',
    fontFamily: Fonts.rounded,
    color: '#2D2D2D',
    letterSpacing: -0.5,
  },
  headerSub: {
    fontSize: 14,
    fontWeight: '500',
    fontFamily: Fonts.rounded,
    color: '#999',
    marginTop: 4,
  },
  searchTagsRow: {
    flexDirection: 'row',
    flexWrap: 'wrap',
    gap: 6,
    marginTop: 10,
  },
  searchTagChip: {
    backgroundColor: '#2D2D2D',
    borderRadius: 14,
    paddingHorizontal: 12,
    paddingVertical: 5,
  },
  searchTagText: {
    fontSize: 12,
    fontWeight: '600',
    fontFamily: Fonts.rounded,
    color: '#FFFFFF',
    letterSpacing: 0.3,
  },
  list: {
    flex: 1,
  },
  listContent: {
    paddingHorizontal: 20,
    paddingBottom: 120,
    gap: 14,
  },
  card: {
    backgroundColor: '#FFFFFF',
    borderRadius: 20,
    padding: 18,
    shadowColor: '#000',
    shadowOffset: { width: 0, height: 2 },
    shadowOpacity: 0.06,
    shadowRadius: 10,
    elevation: 3,
  },
  cardHeader: {
    flexDirection: 'row',
    flexWrap: 'wrap',
    gap: 6,
    marginBottom: 8,
  },
  badge: {
    backgroundColor: '#F3F3F3',
    borderRadius: 12,
    paddingHorizontal: 10,
    paddingVertical: 4,
  },
  badgeText: {
    fontSize: 12,
    fontWeight: '600',
    fontFamily: Fonts.rounded,
    color: '#666',
    textTransform: 'uppercase',
    letterSpacing: 0.5,
  },
  openBadge: {
    backgroundColor: '#E6F9E6',
  },
  openBadgeText: {
    color: '#2E7D32',
  },
  closedBadge: {
    backgroundColor: '#FDE8E8',
  },
  closedBadgeText: {
    color: '#C62828',
  },
  cardTitle: {
    fontSize: 18,
    fontWeight: '700',
    fontFamily: Fonts.rounded,
    color: '#2D2D2D',
    marginBottom: 6,
  },
  cardDescription: {
    fontSize: 14,
    fontFamily: Fonts.sans,
    color: '#666',
    lineHeight: 20,
    marginBottom: 10,
  },
  whyContainer: {
    marginBottom: 10,
  },
  whyText: {
    fontSize: 12,
    fontFamily: Fonts.rounded,
    color: '#8B7355',
    fontWeight: '500',
    lineHeight: 18,
  },
  cardDistance: {
    fontSize: 13,
    fontWeight: '600',
    fontFamily: Fonts.rounded,
    color: '#8B7355',
    marginBottom: 4,
  },
  cardTime: {
    fontSize: 13,
    fontWeight: '600',
    fontFamily: Fonts.rounded,
    color: '#AAA',
  },
  emptyState: {
    alignItems: 'center',
    justifyContent: 'center',
    paddingTop: 80,
    paddingHorizontal: 40,
  },
  emptyTitle: {
    fontSize: 22,
    fontWeight: '700',
    fontFamily: Fonts.rounded,
    color: '#2D2D2D',
    marginBottom: 8,
  },
  emptySubtitle: {
    fontSize: 15,
    fontFamily: Fonts.sans,
    color: '#999',
    textAlign: 'center',
    lineHeight: 22,
  },
});
