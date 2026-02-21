import React from 'react';
import { StyleSheet, View, Text, ScrollView } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';
import { Fonts } from '@/constants/theme';
import { useResults } from '@/contexts/results-context';

export default function ResultsScreen() {
  const insets = useSafeAreaInsets();
  const { results } = useResults();

  const formatTime = (isoString: string) => {
    try {
      const date = new Date(isoString);
      return date.toLocaleDateString('en-US', {
        weekday: 'short',
        month: 'short',
        day: 'numeric',
        hour: 'numeric',
        minute: '2-digit',
      });
    } catch {
      return isoString;
    }
  };

  return (
    <View style={[styles.container, { paddingTop: insets.top }]}>
      <View style={styles.resultsHeader}>
        <Text style={styles.resultsTitle}>Here's what we found</Text>
        <Text style={styles.resultsSubtitle}>
          {results.length > 0
            ? `${results.length} result${results.length !== 1 ? 's' : ''}`
            : 'No results yet — hit "I\'m Bored" to search!'}
        </Text>
      </View>
      <ScrollView
        style={styles.resultsList}
        contentContainerStyle={styles.resultsListContent}
        showsVerticalScrollIndicator={false}
      >
        {results.map((item) => (
          <View key={item.event_id} style={styles.resultCard}>
            <View style={styles.resultCardHeader}>
              <View style={styles.resultCategoryBadge}>
                <Text style={styles.resultCategoryText}>
                  {item.event.parent_category || item.event.categories[0] || 'Event'}
                </Text>
              </View>
              <Text style={styles.resultScore}>
                {Math.round(item.score * 100)}% match
              </Text>
            </View>
            <Text style={styles.resultCardTitle}>{item.event.title}</Text>
            {item.event.description ? (
              <Text style={styles.resultCardDescription} numberOfLines={3}>
                {item.event.description}
              </Text>
            ) : null}
            <Text style={styles.resultCardTime}>
              {formatTime(item.event.start_local)}
            </Text>
            {item.why ? (
              <Text style={styles.resultWhy}>{item.why}</Text>
            ) : null}
          </View>
        ))}
      </ScrollView>
    </View>
  );
}

const styles = StyleSheet.create({
  container: {
    flex: 1,
    backgroundColor: '#F5F0EB',
  },
  resultsHeader: {
    paddingHorizontal: 24,
    paddingTop: 12,
    paddingBottom: 12,
  },
  resultsTitle: {
    fontSize: 28,
    fontWeight: '800',
    fontFamily: Fonts.rounded,
    color: '#2D2D2D',
    letterSpacing: -0.5,
  },
  resultsSubtitle: {
    fontSize: 14,
    fontWeight: '500',
    fontFamily: Fonts.rounded,
    color: '#999',
    marginTop: 4,
  },
  resultsList: {
    flex: 1,
  },
  resultsListContent: {
    paddingHorizontal: 20,
    paddingBottom: 120,
    gap: 14,
  },
  resultCard: {
    backgroundColor: '#FFFFFF',
    borderRadius: 20,
    padding: 18,
    shadowColor: '#000',
    shadowOffset: { width: 0, height: 2 },
    shadowOpacity: 0.06,
    shadowRadius: 10,
    elevation: 3,
  },
  resultCardHeader: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'center',
    marginBottom: 8,
  },
  resultCategoryBadge: {
    backgroundColor: '#F3F3F3',
    borderRadius: 12,
    paddingHorizontal: 10,
    paddingVertical: 4,
  },
  resultCategoryText: {
    fontSize: 12,
    fontWeight: '600',
    fontFamily: Fonts.rounded,
    color: '#666',
    textTransform: 'uppercase',
    letterSpacing: 0.5,
  },
  resultScore: {
    fontSize: 13,
    fontWeight: '600',
    fontFamily: Fonts.rounded,
    color: '#4CAF50',
  },
  resultCardTitle: {
    fontSize: 18,
    fontWeight: '700',
    fontFamily: Fonts.rounded,
    color: '#2D2D2D',
    marginBottom: 6,
  },
  resultCardDescription: {
    fontSize: 14,
    fontFamily: Fonts.sans,
    color: '#666',
    lineHeight: 20,
    marginBottom: 8,
  },
  resultCardTime: {
    fontSize: 13,
    fontWeight: '600',
    fontFamily: Fonts.rounded,
    color: '#AAA',
  },
  resultWhy: {
    fontSize: 13,
    fontFamily: Fonts.sans,
    fontStyle: 'italic',
    color: '#888',
    marginTop: 6,
  },
});
