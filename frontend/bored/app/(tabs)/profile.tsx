import React, { useState } from 'react';
import {
  View,
  Text,
  TouchableOpacity,
  ScrollView,
  StyleSheet,
  TextInput,
} from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';
import { Fonts } from '@/constants/theme';

const ALL_VIBES = [
  'Outdoors', 'Music', 'Food & Drink', 'Art & Culture', 'Nightlife',
  'Wellness', 'Tech', 'Social', 'Travel', 'Sports', 'Gaming', 'Books & Film',
  'Coffee', 'Hiking', 'Yoga', 'Cooking',
];

const STATS = [
  { label: 'Friends', value: '2' },
  { label: 'Groups', value: '2' },
  { label: 'Activities', value: '7' },
];

export default function ProfileScreen() {
  const insets = useSafeAreaInsets();
  const [name, setName] = useState('You');
  const [editingName, setEditingName] = useState(false);
  const [nameInput, setNameInput] = useState('');
  const [selectedVibes, setSelectedVibes] = useState<Set<string>>(
    new Set(['Outdoors', 'Food & Drink', 'Social'])
  );

  const toggleVibe = (v: string) => {
    setSelectedVibes((prev) => {
      const next = new Set(prev);
      if (next.has(v)) next.delete(v);
      else next.add(v);
      return next;
    });
  };

  const startEditName = () => {
    setNameInput(name);
    setEditingName(true);
  };

  const saveName = () => {
    const trimmed = nameInput.trim();
    if (trimmed) setName(trimmed);
    setEditingName(false);
  };

  const initial = name[0]?.toUpperCase() ?? 'Y';

  return (
    <View style={[styles.container, { paddingTop: insets.top }]}>
      <ScrollView
        contentContainerStyle={styles.content}
        showsVerticalScrollIndicator={false}
      >
        {/* Avatar + name */}
        <View style={styles.profileTop}>
          <View style={styles.avatarWrap}>
            <Text style={styles.avatarText}>{initial}</Text>
          </View>

          {editingName ? (
            <View style={styles.nameEditRow}>
              <TextInput
                style={styles.nameInput}
                value={nameInput}
                onChangeText={setNameInput}
                autoFocus
                autoCapitalize="words"
                returnKeyType="done"
                onSubmitEditing={saveName}
                onBlur={saveName}
              />
            </View>
          ) : (
            <TouchableOpacity onPress={startEditName} activeOpacity={0.7}>
              <Text style={styles.profileName}>{name}</Text>
              <Text style={styles.editHint}>Tap to edit name</Text>
            </TouchableOpacity>
          )}
        </View>

        {/* Stats row */}
        <View style={styles.statsRow}>
          {STATS.map((s) => (
            <View key={s.label} style={styles.statBox}>
              <Text style={styles.statValue}>{s.value}</Text>
              <Text style={styles.statLabel}>{s.label}</Text>
            </View>
          ))}
        </View>

        {/* Vibe selector */}
        <View style={styles.section}>
          <Text style={styles.sectionTitle}>Your Vibes</Text>
          <Text style={styles.sectionSub}>
            Select what you're into — this shapes activity suggestions in your groups.
          </Text>
          <View style={styles.vibeGrid}>
            {ALL_VIBES.map((v) => {
              const selected = selectedVibes.has(v);
              return (
                <TouchableOpacity
                  key={v}
                  style={[styles.vibeChip, selected && styles.vibeChipSelected]}
                  onPress={() => toggleVibe(v)}
                  activeOpacity={0.75}
                >
                  <Text style={[styles.vibeChipText, selected && styles.vibeChipTextSelected]}>
                    {v}
                  </Text>
                </TouchableOpacity>
              );
            })}
          </View>
          {selectedVibes.size > 0 && (
            <Text style={styles.vibeCount}>
              {selectedVibes.size} vibe{selectedVibes.size !== 1 ? 's' : ''} selected
            </Text>
          )}
        </View>

        {/* Info banner */}
        <View style={styles.infoBanner}>
          <Text style={styles.infoBannerText}>
            Your vibes are combined with your friends' preferences when suggesting group activities.
          </Text>
        </View>

        {/* Placeholder settings items */}
        <View style={styles.settingsSection}>
          {['Notification preferences', 'Privacy settings', 'About Bored'].map((item) => (
            <TouchableOpacity key={item} style={styles.settingsRow} activeOpacity={0.7}>
              <Text style={styles.settingsLabel}>{item}</Text>
              <Text style={styles.settingsArrow}>›</Text>
            </TouchableOpacity>
          ))}
        </View>
      </ScrollView>
    </View>
  );
}

const styles = StyleSheet.create({
  container: {
    flex: 1,
    backgroundColor: '#F5F0EB',
  },
  content: {
    paddingHorizontal: 20,
    paddingTop: 16,
    paddingBottom: 120,
    gap: 16,
  },
  // Profile top
  profileTop: {
    alignItems: 'center',
    gap: 12,
    paddingVertical: 8,
  },
  avatarWrap: {
    width: 88,
    height: 88,
    borderRadius: 44,
    backgroundColor: '#E8D5C4',
    alignItems: 'center',
    justifyContent: 'center',
    shadowColor: '#000',
    shadowOffset: { width: 0, height: 2 },
    shadowOpacity: 0.08,
    shadowRadius: 10,
    elevation: 3,
  },
  avatarText: {
    fontSize: 36,
    fontWeight: '800',
    fontFamily: Fonts.rounded,
    color: '#2D2D2D',
  },
  profileName: {
    fontSize: 26,
    fontWeight: '800',
    fontFamily: Fonts.rounded,
    color: '#2D2D2D',
    textAlign: 'center',
    letterSpacing: -0.3,
  },
  editHint: {
    fontSize: 12,
    fontFamily: Fonts.sans,
    color: '#BBB',
    textAlign: 'center',
    marginTop: 2,
  },
  nameEditRow: {
    width: 200,
  },
  nameInput: {
    fontSize: 22,
    fontWeight: '700',
    fontFamily: Fonts.rounded,
    color: '#2D2D2D',
    textAlign: 'center',
    borderBottomWidth: 2,
    borderBottomColor: '#2D2D2D',
    paddingVertical: 4,
  },
  // Stats
  statsRow: {
    flexDirection: 'row',
    backgroundColor: '#fff',
    borderRadius: 20,
    overflow: 'hidden',
    shadowColor: '#000',
    shadowOffset: { width: 0, height: 1 },
    shadowOpacity: 0.05,
    shadowRadius: 8,
    elevation: 2,
  },
  statBox: {
    flex: 1,
    alignItems: 'center',
    paddingVertical: 16,
    borderRightWidth: 1,
    borderRightColor: '#F5F5F5',
  },
  statValue: {
    fontSize: 24,
    fontWeight: '800',
    fontFamily: Fonts.rounded,
    color: '#2D2D2D',
  },
  statLabel: {
    fontSize: 12,
    fontFamily: Fonts.rounded,
    color: '#999',
    marginTop: 2,
    fontWeight: '500',
  },
  // Section
  section: {
    backgroundColor: '#fff',
    borderRadius: 20,
    padding: 18,
    gap: 12,
    shadowColor: '#000',
    shadowOffset: { width: 0, height: 1 },
    shadowOpacity: 0.05,
    shadowRadius: 8,
    elevation: 2,
  },
  sectionTitle: {
    fontSize: 17,
    fontWeight: '700',
    fontFamily: Fonts.rounded,
    color: '#2D2D2D',
  },
  sectionSub: {
    fontSize: 13,
    fontFamily: Fonts.sans,
    color: '#999',
    lineHeight: 18,
    marginTop: -4,
  },
  vibeGrid: {
    flexDirection: 'row',
    flexWrap: 'wrap',
    gap: 8,
  },
  vibeChip: {
    backgroundColor: '#F5F0EB',
    borderRadius: 20,
    paddingHorizontal: 14,
    paddingVertical: 8,
    borderWidth: 1.5,
    borderColor: 'transparent',
  },
  vibeChipSelected: {
    backgroundColor: '#2D2D2D',
    borderColor: '#2D2D2D',
  },
  vibeChipText: {
    fontSize: 13,
    fontWeight: '600',
    fontFamily: Fonts.rounded,
    color: '#888',
  },
  vibeChipTextSelected: {
    color: '#fff',
  },
  vibeCount: {
    fontSize: 12,
    fontFamily: Fonts.sans,
    color: '#AAA',
    marginTop: 2,
  },
  // Info banner
  infoBanner: {
    backgroundColor: '#EDE8E2',
    borderRadius: 16,
    padding: 16,
  },
  infoBannerText: {
    fontSize: 13,
    fontFamily: Fonts.sans,
    color: '#888',
    lineHeight: 19,
    textAlign: 'center',
  },
  // Settings
  settingsSection: {
    backgroundColor: '#fff',
    borderRadius: 20,
    overflow: 'hidden',
    shadowColor: '#000',
    shadowOffset: { width: 0, height: 1 },
    shadowOpacity: 0.05,
    shadowRadius: 8,
    elevation: 2,
  },
  settingsRow: {
    flexDirection: 'row',
    alignItems: 'center',
    paddingHorizontal: 18,
    paddingVertical: 16,
    borderBottomWidth: 1,
    borderBottomColor: '#F5F5F5',
  },
  settingsLabel: {
    flex: 1,
    fontSize: 15,
    fontFamily: Fonts.sans,
    color: '#2D2D2D',
    fontWeight: '500',
  },
  settingsArrow: {
    fontSize: 20,
    color: '#CCC',
    fontFamily: Fonts.rounded,
  },
});
