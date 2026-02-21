import React, { useState, useMemo } from 'react';
import {
  View,
  Text,
  TouchableOpacity,
  ScrollView,
  StyleSheet,
  TextInput,
  KeyboardAvoidingView,
  Platform,
} from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';
import { Fonts } from '@/constants/theme';

// ─── Types ───────────────────────────────────────────────────────────────────

type Member = {
  id: string;
  displayName: string;
  handle: string;
  vibes: string[];
  location: string;
};

type Activity = {
  id: string;
  title: string;
  time: string;
  category: string;
  matchVibes: string[];
};

type Group = {
  id: string;
  name: string;
  memberIds: string[];
  activities: Activity[];
};

type Screen = 'list' | 'detail' | 'create';

// ─── Mock Data ────────────────────────────────────────────────────────────────

const ALL_FRIENDS: Member[] = [
  { id: '1', displayName: 'Maya Chen', handle: 'maya_chen', vibes: ['Outdoors', 'Yoga', 'Coffee'], location: 'Midtown' },
  { id: '2', displayName: 'Jordan Park', handle: 'jordanpark', vibes: ['Music', 'Nightlife', 'Food'], location: 'Little Five Points' },
  { id: '3', displayName: 'Alex Rivera', handle: 'alexrivera', vibes: ['Art', 'Culture', 'Travel'], location: 'Old Fourth Ward' },
  { id: '4', displayName: 'Sam Torres', handle: 'sam_torres', vibes: ['Hiking', 'Wellness', 'Outdoors'], location: 'Buckhead' },
  { id: '5', displayName: 'Priya Nair', handle: 'priya.nair', vibes: ['Food', 'Cooking', 'Social'], location: 'Decatur' },
  { id: '6', displayName: 'Chris Lee', handle: 'chrislee', vibes: ['Gaming', 'Tech', 'Fun'], location: 'Downtown' },
  { id: '7', displayName: 'Dana Kim', handle: 'danakim', vibes: ['Jazz', 'Books', 'Chill'], location: 'Ponce City' },
  { id: '8', displayName: 'Morgan Webb', handle: 'morganwebb', vibes: ['Sports', 'Active', 'Social'], location: 'Inman Park' },
];

const ACTIVITY_POOL: Activity[] = [
  { id: 'p1', title: 'Sunset Hike at Stone Mountain', time: 'Tonight, 6:30 PM', category: 'Outdoors', matchVibes: ['Outdoors', 'Hiking', 'Wellness', 'Active', 'Social', 'Yoga'] },
  { id: 'p2', title: 'Jazz Night at Kimball House', time: 'Tonight, 8:00 PM', category: 'Music', matchVibes: ['Music', 'Nightlife', 'Jazz', 'Chill', 'Social'] },
  { id: 'p3', title: 'Atlanta Contemporary Art Center', time: 'Tomorrow, 12:00 PM', category: 'Culture', matchVibes: ['Art', 'Culture', 'Travel', 'Social'] },
  { id: 'p4', title: 'Beltline Art Walk', time: 'Sat, Mar 1, 10:00 AM', category: 'Outdoors', matchVibes: ['Art', 'Outdoors', 'Travel', 'Social', 'Coffee', 'Culture'] },
  { id: 'p5', title: 'Ponce City Market Food Tour', time: 'Tomorrow, 11:00 AM', category: 'Food', matchVibes: ['Food', 'Cooking', 'Social', 'Coffee'] },
  { id: 'p6', title: 'Piedmont Park Farmers Market', time: 'Sat, Mar 1, 9:00 AM', category: 'Wellness', matchVibes: ['Wellness', 'Food', 'Outdoors', 'Social', 'Yoga', 'Coffee'] },
  { id: 'p7', title: 'Morning Trail Run', time: 'Sun, Mar 2, 7:00 AM', category: 'Active', matchVibes: ['Active', 'Outdoors', 'Wellness', 'Hiking', 'Sports'] },
  { id: 'p8', title: 'Pottery Workshop at Mudfire', time: 'Tomorrow, 2:00 PM', category: 'Workshop', matchVibes: ['Art', 'Culture', 'Chill', 'Social', 'Books'] },
  { id: 'p9', title: 'Comedy Night at The Punchline', time: 'Fri, Feb 28, 9:00 PM', category: 'Nightlife', matchVibes: ['Fun', 'Gaming', 'Nightlife', 'Social', 'Music'] },
  { id: 'p10', title: 'Tech Networking Mixer', time: 'Thu, Feb 27, 6:30 PM', category: 'Professional', matchVibes: ['Tech', 'Social', 'Professional', 'Gaming'] },
  { id: 'p11', title: 'Karaoke at MF Bar', time: 'Fri, Feb 28, 10:00 PM', category: 'Nightlife', matchVibes: ['Nightlife', 'Music', 'Social', 'Fun', 'Food'] },
  { id: 'p12', title: 'Book Club at Little Shop of Stories', time: 'Sun, Mar 2, 3:00 PM', category: 'Social', matchVibes: ['Books', 'Chill', 'Social', 'Culture', 'Coffee'] },
  { id: 'p13', title: 'Rooftop Brunch at Ponce City Market', time: 'Sat, Mar 1, 11:00 AM', category: 'Food', matchVibes: ['Food', 'Social', 'Nightlife', 'Travel', 'Music'] },
  { id: 'p14', title: 'Yoga in Centennial Olympic Park', time: 'Sun, Mar 2, 9:00 AM', category: 'Wellness', matchVibes: ['Yoga', 'Wellness', 'Outdoors', 'Active', 'Chill'] },
];

const INITIAL_GROUPS: Group[] = [
  {
    id: 'g1',
    name: 'Weekend Crew',
    memberIds: ['1', '2', '3'],
    activities: [
      { id: 'a1', title: 'Sunset Hike at Stone Mountain', time: 'Tonight, 6:30 PM', category: 'Outdoors', matchVibes: ['Outdoors', 'Social'] },
      { id: 'a2', title: 'Jazz Night at Kimball House', time: 'Tonight, 8:00 PM', category: 'Music', matchVibes: ['Music', 'Nightlife'] },
      { id: 'a3', title: 'Atlanta Contemporary Art Center', time: 'Tomorrow, 12:00 PM', category: 'Culture', matchVibes: ['Art', 'Culture'] },
      { id: 'a4', title: 'Beltline Art Walk', time: 'Sat, Mar 1, 10:00 AM', category: 'Outdoors', matchVibes: ['Art', 'Outdoors'] },
    ],
  },
  {
    id: 'g2',
    name: 'Foodies ATL',
    memberIds: ['5', '8', '4'],
    activities: [
      { id: 'b1', title: 'Ponce City Market Food Tour', time: 'Tomorrow, 11:00 AM', category: 'Food', matchVibes: ['Food', 'Social'] },
      { id: 'b2', title: 'Piedmont Park Farmers Market', time: 'Sat, Mar 1, 9:00 AM', category: 'Wellness', matchVibes: ['Wellness', 'Outdoors'] },
      { id: 'b3', title: 'Morning Trail Run', time: 'Sun, Mar 2, 7:00 AM', category: 'Active', matchVibes: ['Active', 'Outdoors'] },
    ],
  },
];

// ─── Helpers ──────────────────────────────────────────────────────────────────

function suggestActivities(memberIds: string[]): Activity[] {
  const members = ALL_FRIENDS.filter((f) => memberIds.includes(f.id));
  const allVibes = members.flatMap((m) => m.vibes);

  const scored = ACTIVITY_POOL.map((a) => {
    const matched = a.matchVibes.filter((v) => allVibes.includes(v));
    return { ...a, score: matched.length, matchVibes: matched.slice(0, 2) };
  })
    .filter((a) => a.score > 0)
    .sort((a, b) => b.score - a.score);

  // Deduplicate categories — prefer variety
  const seen = new Set<string>();
  const diverse: typeof scored = [];
  for (const a of scored) {
    if (!seen.has(a.category)) {
      seen.add(a.category);
      diverse.push(a);
    }
    if (diverse.length === 4) break;
  }
  // Backfill if fewer than 4
  if (diverse.length < 4) {
    for (const a of scored) {
      if (!diverse.find((d) => d.id === a.id)) diverse.push(a);
      if (diverse.length === 4) break;
    }
  }
  return diverse.slice(0, 4);
}

function getCombinedVibes(memberIds: string[]): string[] {
  const members = ALL_FRIENDS.filter((f) => memberIds.includes(f.id));
  const counts: Record<string, number> = {};
  for (const m of members) {
    for (const v of m.vibes) counts[v] = (counts[v] || 0) + 1;
  }
  return Object.entries(counts)
    .sort((a, b) => b[1] - a[1])
    .map(([v]) => v)
    .slice(0, 6);
}

function getInitial(name: string) {
  return name[0]?.toUpperCase() ?? '?';
}

const AVATAR_COLORS = ['#E8D5C4', '#C4D5E8', '#D5E8C4', '#E8C4D5', '#D5C4E8', '#E8E4C4', '#C4E8E4', '#E8C4C4'];
function avatarColor(id: string) {
  return AVATAR_COLORS[parseInt(id, 10) % AVATAR_COLORS.length];
}

// ─── Sub-components ───────────────────────────────────────────────────────────

function ActivityCard({ activity }: { activity: Activity }) {
  return (
    <View style={styles.activityCard}>
      <View style={styles.activityCardHeader}>
        <View style={styles.badge}>
          <Text style={styles.badgeText}>{activity.category}</Text>
        </View>
        <Text style={styles.activityTime}>{activity.time}</Text>
      </View>
      <Text style={styles.activityTitle}>{activity.title}</Text>
      {activity.matchVibes.length > 0 && (
        <View style={styles.matchRow}>
          <Text style={styles.matchLabel}>Matches: </Text>
          <Text style={styles.matchVibes}>{activity.matchVibes.join(', ')}</Text>
        </View>
      )}
    </View>
  );
}

function MemberRow({ member }: { member: Member }) {
  return (
    <View style={styles.memberRow}>
      <View style={[styles.avatar, { backgroundColor: avatarColor(member.id) }]}>
        <Text style={styles.avatarText}>{getInitial(member.displayName)}</Text>
      </View>
      <View style={styles.memberInfo}>
        <Text style={styles.memberName}>{member.displayName}</Text>
        <Text style={styles.memberVibes}>{member.vibes.join(' · ')}</Text>
      </View>
      <Text style={styles.memberLocation}>{member.location}</Text>
    </View>
  );
}

// ─── Group List ───────────────────────────────────────────────────────────────

function GroupList({
  groups,
  onSelect,
  onCreate,
}: {
  groups: Group[];
  onSelect: (id: string) => void;
  onCreate: () => void;
}) {
  const insets = useSafeAreaInsets();
  return (
    <View style={[styles.container, { paddingTop: insets.top }]}>
      <View style={styles.header}>
        <Text style={styles.headerTitle}>Groups</Text>
        <Text style={styles.headerSub}>Plan activities with your crew</Text>
      </View>

      <ScrollView
        contentContainerStyle={styles.listContent}
        showsVerticalScrollIndicator={false}
      >
        <TouchableOpacity style={styles.createBtn} onPress={onCreate} activeOpacity={0.8}>
          <Text style={styles.createBtnPlus}>+</Text>
          <Text style={styles.createBtnText}>Create a group</Text>
        </TouchableOpacity>

        {groups.map((group) => {
          const members = ALL_FRIENDS.filter((f) => group.memberIds.includes(f.id));
          const combinedVibes = getCombinedVibes(group.memberIds);
          return (
            <TouchableOpacity
              key={group.id}
              style={styles.groupCard}
              onPress={() => onSelect(group.id)}
              activeOpacity={0.85}
            >
              <View style={styles.groupCardTop}>
                <View style={styles.groupAvatarStack}>
                  {members.slice(0, 3).map((m, i) => (
                    <View
                      key={m.id}
                      style={[
                        styles.stackedAvatar,
                        { backgroundColor: avatarColor(m.id), marginLeft: i === 0 ? 0 : -10, zIndex: 3 - i },
                      ]}
                    >
                      <Text style={styles.stackedAvatarText}>{getInitial(m.displayName)}</Text>
                    </View>
                  ))}
                </View>
                <View style={styles.groupCardMeta}>
                  <Text style={styles.groupName}>{group.name}</Text>
                  <Text style={styles.groupMemberCount}>
                    {members.map((m) => m.displayName.split(' ')[0]).join(', ')}
                  </Text>
                </View>
                <Text style={styles.groupArrow}>›</Text>
              </View>
              <View style={styles.vibeRow}>
                {combinedVibes.slice(0, 4).map((v) => (
                  <View key={v} style={styles.vibePill}>
                    <Text style={styles.vibePillText}>{v}</Text>
                  </View>
                ))}
              </View>
              <Text style={styles.groupActivitiesHint}>
                {group.activities.length} suggested activities
              </Text>
            </TouchableOpacity>
          );
        })}
      </ScrollView>
    </View>
  );
}

// ─── Group Detail ─────────────────────────────────────────────────────────────

function GroupDetail({
  group,
  onBack,
}: {
  group: Group;
  onBack: () => void;
}) {
  const insets = useSafeAreaInsets();
  const members = ALL_FRIENDS.filter((f) => group.memberIds.includes(f.id));
  const combinedVibes = getCombinedVibes(group.memberIds);

  return (
    <View style={[styles.container, { paddingTop: insets.top }]}>
      <View style={styles.detailHeader}>
        <TouchableOpacity onPress={onBack} style={styles.backBtn} activeOpacity={0.7}>
          <Text style={styles.backBtnText}>‹ Back</Text>
        </TouchableOpacity>
        <Text style={styles.detailTitle}>{group.name}</Text>
      </View>

      <ScrollView
        contentContainerStyle={styles.detailContent}
        showsVerticalScrollIndicator={false}
      >
        {/* Members */}
        <Text style={styles.sectionLabel}>Members · {members.length}</Text>
        <View style={styles.section}>
          {members.map((m) => (
            <MemberRow key={m.id} member={m} />
          ))}
        </View>

        {/* Combined vibes */}
        <Text style={styles.sectionLabel}>Combined Vibes</Text>
        <View style={styles.vibeGrid}>
          {combinedVibes.map((v) => (
            <View key={v} style={styles.vibePillLarge}>
              <Text style={styles.vibePillLargeText}>{v}</Text>
            </View>
          ))}
        </View>

        {/* Suggested activities */}
        <Text style={styles.sectionLabel}>Suggested for your group</Text>
        <Text style={styles.sectionHint}>
          Based on everyone's vibes and Atlanta locations
        </Text>
        {group.activities.map((a) => (
          <ActivityCard key={a.id} activity={a} />
        ))}
      </ScrollView>
    </View>
  );
}

// ─── Create Group ─────────────────────────────────────────────────────────────

function CreateGroup({
  onBack,
  onCreate,
}: {
  onBack: () => void;
  onCreate: (name: string, memberIds: string[]) => void;
}) {
  const insets = useSafeAreaInsets();
  const [name, setName] = useState('');
  const [selectedIds, setSelectedIds] = useState<Set<string>>(new Set());

  const toggle = (id: string) => {
    setSelectedIds((prev) => {
      const next = new Set(prev);
      if (next.has(id)) next.delete(id);
      else next.add(id);
      return next;
    });
  };

  const canCreate = name.trim().length > 0 && selectedIds.size >= 1;

  const previewVibes = useMemo(
    () => getCombinedVibes([...selectedIds]),
    [selectedIds]
  );

  return (
    <KeyboardAvoidingView
      style={{ flex: 1 }}
      behavior={Platform.OS === 'ios' ? 'padding' : undefined}
    >
      <View style={[styles.container, { paddingTop: insets.top }]}>
        <View style={styles.detailHeader}>
          <TouchableOpacity onPress={onBack} style={styles.backBtn} activeOpacity={0.7}>
            <Text style={styles.backBtnText}>‹ Back</Text>
          </TouchableOpacity>
          <Text style={styles.detailTitle}>New Group</Text>
        </View>

        <ScrollView
          contentContainerStyle={styles.detailContent}
          keyboardShouldPersistTaps="handled"
          showsVerticalScrollIndicator={false}
        >
          {/* Name input */}
          <Text style={styles.sectionLabel}>Group Name</Text>
          <TextInput
            style={styles.nameInput}
            value={name}
            onChangeText={setName}
            placeholder="e.g. Weekend Crew"
            placeholderTextColor="#BBB"
            autoCapitalize="words"
            returnKeyType="done"
          />

          {/* Friend picker */}
          <Text style={styles.sectionLabel}>Add Members</Text>
          <View style={styles.section}>
            {ALL_FRIENDS.map((f) => {
              const selected = selectedIds.has(f.id);
              return (
                <TouchableOpacity
                  key={f.id}
                  style={[styles.friendPickerRow, selected && styles.friendPickerRowSelected]}
                  onPress={() => toggle(f.id)}
                  activeOpacity={0.75}
                >
                  <View style={[styles.avatar, { backgroundColor: avatarColor(f.id) }]}>
                    <Text style={styles.avatarText}>{getInitial(f.displayName)}</Text>
                  </View>
                  <View style={styles.memberInfo}>
                    <Text style={styles.memberName}>{f.displayName}</Text>
                    <Text style={styles.memberVibes}>{f.vibes.join(' · ')}</Text>
                  </View>
                  <View style={[styles.checkCircle, selected && styles.checkCircleSelected]}>
                    {selected && <Text style={styles.checkMark}>✓</Text>}
                  </View>
                </TouchableOpacity>
              );
            })}
          </View>

          {/* Vibe preview */}
          {selectedIds.size > 0 && (
            <>
              <Text style={styles.sectionLabel}>Group Vibe Preview</Text>
              <View style={styles.vibeGrid}>
                {previewVibes.map((v) => (
                  <View key={v} style={styles.vibePillLarge}>
                    <Text style={styles.vibePillLargeText}>{v}</Text>
                  </View>
                ))}
              </View>
              <Text style={styles.sectionHint}>
                Activities will be suggested based on these shared vibes.
              </Text>
            </>
          )}

          {/* Create button */}
          <TouchableOpacity
            style={[styles.createConfirmBtn, !canCreate && styles.createConfirmBtnDisabled]}
            onPress={() => canCreate && onCreate(name.trim(), [...selectedIds])}
            activeOpacity={0.85}
            disabled={!canCreate}
          >
            <Text style={styles.createConfirmBtnText}>
              Create Group {selectedIds.size > 0 ? `· ${selectedIds.size + 1} people` : ''}
            </Text>
          </TouchableOpacity>
        </ScrollView>
      </View>
    </KeyboardAvoidingView>
  );
}

// ─── Main Screen ──────────────────────────────────────────────────────────────

export default function GroupsScreen() {
  const [screen, setScreen] = useState<Screen>('list');
  const [selectedGroupId, setSelectedGroupId] = useState<string | null>(null);
  const [groups, setGroups] = useState<Group[]>(INITIAL_GROUPS);

  const selectedGroup = groups.find((g) => g.id === selectedGroupId) ?? null;

  const handleCreate = (name: string, memberIds: string[]) => {
    const newGroup: Group = {
      id: `g${Date.now()}`,
      name,
      memberIds,
      activities: suggestActivities(memberIds),
    };
    setGroups((prev) => [newGroup, ...prev]);
    setSelectedGroupId(newGroup.id);
    setScreen('detail');
  };

  if (screen === 'detail' && selectedGroup) {
    return (
      <GroupDetail
        group={selectedGroup}
        onBack={() => setScreen('list')}
      />
    );
  }

  if (screen === 'create') {
    return (
      <CreateGroup
        onBack={() => setScreen('list')}
        onCreate={handleCreate}
      />
    );
  }

  return (
    <GroupList
      groups={groups}
      onSelect={(id) => { setSelectedGroupId(id); setScreen('detail'); }}
      onCreate={() => setScreen('create')}
    />
  );
}

// ─── Styles ───────────────────────────────────────────────────────────────────

const styles = StyleSheet.create({
  container: {
    flex: 1,
    backgroundColor: '#F5F0EB',
  },
  // Header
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
    marginTop: 2,
  },
  listContent: {
    paddingHorizontal: 20,
    paddingBottom: 120,
    gap: 14,
  },
  // Create button
  createBtn: {
    flexDirection: 'row',
    alignItems: 'center',
    backgroundColor: '#2D2D2D',
    borderRadius: 18,
    padding: 18,
    gap: 10,
  },
  createBtnPlus: {
    fontSize: 22,
    color: '#fff',
    lineHeight: 24,
    fontFamily: Fonts.rounded,
  },
  createBtnText: {
    fontSize: 16,
    fontWeight: '700',
    fontFamily: Fonts.rounded,
    color: '#fff',
  },
  // Group card
  groupCard: {
    backgroundColor: '#fff',
    borderRadius: 20,
    padding: 18,
    shadowColor: '#000',
    shadowOffset: { width: 0, height: 2 },
    shadowOpacity: 0.06,
    shadowRadius: 10,
    elevation: 3,
    gap: 12,
  },
  groupCardTop: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 12,
  },
  groupAvatarStack: {
    flexDirection: 'row',
    alignItems: 'center',
  },
  stackedAvatar: {
    width: 34,
    height: 34,
    borderRadius: 17,
    alignItems: 'center',
    justifyContent: 'center',
    borderWidth: 2,
    borderColor: '#fff',
  },
  stackedAvatarText: {
    fontSize: 13,
    fontWeight: '700',
    fontFamily: Fonts.rounded,
    color: '#2D2D2D',
  },
  groupCardMeta: {
    flex: 1,
  },
  groupName: {
    fontSize: 17,
    fontWeight: '700',
    fontFamily: Fonts.rounded,
    color: '#2D2D2D',
  },
  groupMemberCount: {
    fontSize: 13,
    fontFamily: Fonts.sans,
    color: '#999',
    marginTop: 2,
  },
  groupArrow: {
    fontSize: 22,
    color: '#CCC',
    fontFamily: Fonts.rounded,
  },
  vibeRow: {
    flexDirection: 'row',
    flexWrap: 'wrap',
    gap: 6,
  },
  vibePill: {
    backgroundColor: '#F5F0EB',
    borderRadius: 10,
    paddingHorizontal: 10,
    paddingVertical: 4,
  },
  vibePillText: {
    fontSize: 12,
    fontWeight: '600',
    fontFamily: Fonts.rounded,
    color: '#888',
  },
  groupActivitiesHint: {
    fontSize: 12,
    fontFamily: Fonts.sans,
    color: '#BBB',
  },
  // Detail
  detailHeader: {
    paddingHorizontal: 24,
    paddingTop: 12,
    paddingBottom: 16,
    gap: 4,
  },
  backBtn: {
    alignSelf: 'flex-start',
  },
  backBtnText: {
    fontSize: 16,
    fontWeight: '600',
    fontFamily: Fonts.rounded,
    color: '#888',
  },
  detailTitle: {
    fontSize: 28,
    fontWeight: '800',
    fontFamily: Fonts.rounded,
    color: '#2D2D2D',
    letterSpacing: -0.5,
  },
  detailContent: {
    paddingHorizontal: 20,
    paddingBottom: 120,
    gap: 10,
  },
  sectionLabel: {
    fontSize: 13,
    fontWeight: '700',
    fontFamily: Fonts.rounded,
    color: '#888',
    textTransform: 'uppercase',
    letterSpacing: 0.5,
    marginTop: 8,
  },
  sectionHint: {
    fontSize: 13,
    fontFamily: Fonts.sans,
    color: '#AAA',
    marginTop: -4,
    marginBottom: 4,
  },
  section: {
    backgroundColor: '#fff',
    borderRadius: 18,
    overflow: 'hidden',
    shadowColor: '#000',
    shadowOffset: { width: 0, height: 1 },
    shadowOpacity: 0.05,
    shadowRadius: 6,
    elevation: 2,
  },
  // Member row
  memberRow: {
    flexDirection: 'row',
    alignItems: 'center',
    padding: 14,
    gap: 12,
    borderBottomWidth: 1,
    borderBottomColor: '#F5F5F5',
  },
  avatar: {
    width: 40,
    height: 40,
    borderRadius: 20,
    alignItems: 'center',
    justifyContent: 'center',
  },
  avatarText: {
    fontSize: 16,
    fontWeight: '700',
    fontFamily: Fonts.rounded,
    color: '#2D2D2D',
  },
  memberInfo: {
    flex: 1,
    gap: 2,
  },
  memberName: {
    fontSize: 15,
    fontWeight: '700',
    fontFamily: Fonts.rounded,
    color: '#2D2D2D',
  },
  memberVibes: {
    fontSize: 12,
    fontFamily: Fonts.sans,
    color: '#AAA',
  },
  memberLocation: {
    fontSize: 12,
    fontFamily: Fonts.rounded,
    color: '#BBB',
    fontWeight: '500',
  },
  // Vibe grid
  vibeGrid: {
    flexDirection: 'row',
    flexWrap: 'wrap',
    gap: 8,
    marginTop: 2,
  },
  vibePillLarge: {
    backgroundColor: '#F0EDE8',
    borderRadius: 12,
    paddingHorizontal: 14,
    paddingVertical: 7,
  },
  vibePillLargeText: {
    fontSize: 13,
    fontWeight: '600',
    fontFamily: Fonts.rounded,
    color: '#555',
  },
  // Activity card
  activityCard: {
    backgroundColor: '#fff',
    borderRadius: 18,
    padding: 16,
    shadowColor: '#000',
    shadowOffset: { width: 0, height: 1 },
    shadowOpacity: 0.06,
    shadowRadius: 8,
    elevation: 2,
    gap: 6,
  },
  activityCardHeader: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
  },
  badge: {
    backgroundColor: '#F3F3F3',
    borderRadius: 10,
    paddingHorizontal: 10,
    paddingVertical: 4,
  },
  badgeText: {
    fontSize: 11,
    fontWeight: '600',
    fontFamily: Fonts.rounded,
    color: '#666',
    textTransform: 'uppercase',
    letterSpacing: 0.4,
  },
  activityTime: {
    fontSize: 12,
    fontWeight: '500',
    fontFamily: Fonts.rounded,
    color: '#AAA',
  },
  activityTitle: {
    fontSize: 16,
    fontWeight: '700',
    fontFamily: Fonts.rounded,
    color: '#2D2D2D',
  },
  matchRow: {
    flexDirection: 'row',
    alignItems: 'center',
  },
  matchLabel: {
    fontSize: 12,
    fontFamily: Fonts.sans,
    color: '#AAA',
  },
  matchVibes: {
    fontSize: 12,
    fontWeight: '600',
    fontFamily: Fonts.rounded,
    color: '#888',
  },
  // Create form
  nameInput: {
    backgroundColor: '#fff',
    borderRadius: 16,
    paddingHorizontal: 18,
    paddingVertical: 15,
    fontSize: 17,
    fontFamily: Fonts.sans,
    color: '#2D2D2D',
    borderWidth: 1.5,
    borderColor: '#EBEBEB',
    shadowColor: '#000',
    shadowOffset: { width: 0, height: 1 },
    shadowOpacity: 0.04,
    shadowRadius: 6,
    elevation: 1,
  },
  friendPickerRow: {
    flexDirection: 'row',
    alignItems: 'center',
    padding: 14,
    gap: 12,
    borderBottomWidth: 1,
    borderBottomColor: '#F5F5F5',
  },
  friendPickerRowSelected: {
    backgroundColor: '#FAFAF8',
  },
  checkCircle: {
    width: 26,
    height: 26,
    borderRadius: 13,
    borderWidth: 2,
    borderColor: '#DDD',
    alignItems: 'center',
    justifyContent: 'center',
  },
  checkCircleSelected: {
    backgroundColor: '#2D2D2D',
    borderColor: '#2D2D2D',
  },
  checkMark: {
    color: '#fff',
    fontSize: 13,
    fontWeight: '700',
  },
  createConfirmBtn: {
    backgroundColor: '#2D2D2D',
    borderRadius: 16,
    paddingVertical: 16,
    alignItems: 'center',
    marginTop: 16,
  },
  createConfirmBtnDisabled: {
    opacity: 0.35,
  },
  createConfirmBtnText: {
    color: '#fff',
    fontSize: 16,
    fontWeight: '700',
    fontFamily: Fonts.rounded,
  },
});
