import React from 'react';
import { StyleSheet, View, Text, ScrollView } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';
import { Fonts } from '@/constants/theme';

const RESULTS = [
  {
    id: '1',
    title: 'Jazz Night at The Blue Note',
    category: 'Music',
    distance: '2.3 mi',
    time: 'Tonight, 8 PM',
    description: 'Live jazz trio performing classic standards and modern improvisation.',
  },
  {
    id: '2',
    title: 'Sunset Hike at Piedmont Park',
    category: 'Outdoors',
    distance: '4.1 mi',
    time: 'Tomorrow, 5 PM',
    description: 'Guided sunset hike with amazing city skyline views.',
  },
  {
    id: '3',
    title: 'Pottery Workshop',
    category: 'Art',
    distance: '1.8 mi',
    time: 'Sat, 11 AM',
    description: 'Hands-on wheel throwing class for all skill levels. Materials included.',
  },
  {
    id: '4',
    title: 'Food Truck Festival',
    category: 'Food',
    distance: '3.5 mi',
    time: 'This Weekend',
    description: '20+ local food trucks with live music and lawn games.',
  },
  {
    id: '5',
    title: 'Morning Yoga in the Park',
    category: 'Fitness',
    distance: '0.8 mi',
    time: 'Daily, 7 AM',
    description: 'Free community yoga session. Bring your own mat.',
  },
];

export default function ResultsScreen() {
  const insets = useSafeAreaInsets();

  return (
    <View style={[styles.container, { paddingTop: insets.top }]}>
      <View style={styles.resultsHeader}>
        <Text style={styles.resultsTitle}>Here's what we found</Text>
      </View>
      <ScrollView
        style={styles.resultsList}
        contentContainerStyle={styles.resultsListContent}
        showsVerticalScrollIndicator={false}
      >
        {RESULTS.map((item) => (
          <View key={item.id} style={styles.resultCard}>
            <View style={styles.resultCardHeader}>
              <View style={styles.resultCategoryBadge}>
                <Text style={styles.resultCategoryText}>{item.category}</Text>
              </View>
              <Text style={styles.resultDistance}>{item.distance}</Text>
            </View>
            <Text style={styles.resultCardTitle}>{item.title}</Text>
            <Text style={styles.resultCardDescription}>{item.description}</Text>
            <Text style={styles.resultCardTime}>{item.time}</Text>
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
  resultDistance: {
    fontSize: 13,
    fontWeight: '500',
    fontFamily: Fonts.rounded,
    color: '#999',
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
});
