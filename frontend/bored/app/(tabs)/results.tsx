import React from 'react';
import { StyleSheet, View, Text, ScrollView } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';
import { Fonts } from '@/constants/theme';

type Result = {
  id: string;
  category: string;
  title: string;
  description: string;
  time: string;
};

const RESULTS: Result[] = [
  {
    id: '1',
    category: 'Music',
    title: 'Jazz Night at Kimball House',
    description: 'Live jazz quartet performing classics and originals in an intimate candlelit setting.',
    time: 'Tonight, 8:00 PM',
  },
  {
    id: '2',
    category: 'Outdoors',
    title: 'Sunset Hike at Stone Mountain',
    description: 'Guided evening hike to the summit with panoramic Atlanta skyline views.',
    time: 'Tonight, 6:30 PM',
  },
  {
    id: '3',
    category: 'Workshop',
    title: 'Pottery Workshop',
    description: 'Beginner-friendly wheel throwing class. All materials provided. Small groups only.',
    time: 'Tomorrow, 11:00 AM',
  },
  {
    id: '4',
    category: 'Food',
    title: 'Ponce City Market Food Truck Fest',
    description: 'Over 20 local food trucks gathered for an evening of bites, drinks, and live music.',
    time: 'Tomorrow, 5:00 PM',
  },
  {
    id: '5',
    category: 'Wellness',
    title: 'Morning Yoga in Piedmont Park',
    description: 'All-levels outdoor flow session led by certified instructors. Bring your own mat.',
    time: 'Sat, Mar 1, 8:00 AM',
  },
];

export default function ResultsScreen() {
  const insets = useSafeAreaInsets();

  return (
    <View style={[styles.container, { paddingTop: insets.top }]}>
      <View style={styles.header}>
        <Text style={styles.headerTitle}>Results</Text>
        <Text style={styles.headerSub}>Here's what's happening nearby</Text>
      </View>

      <ScrollView
        style={styles.list}
        contentContainerStyle={styles.listContent}
        showsVerticalScrollIndicator={false}
      >
        {RESULTS.map((item) => (
          <View key={item.id} style={styles.card}>
            <View style={styles.cardHeader}>
              <View style={styles.badge}>
                <Text style={styles.badgeText}>{item.category}</Text>
              </View>
            </View>
            <Text style={styles.cardTitle}>{item.title}</Text>
            <Text style={styles.cardDescription}>{item.description}</Text>
            <Text style={styles.cardTime}>{item.time}</Text>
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
  cardTime: {
    fontSize: 13,
    fontWeight: '600',
    fontFamily: Fonts.rounded,
    color: '#AAA',
  },
});
