from collections import defaultdict
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db.models import Sum, Max
from django.http import HttpResponse
from django.shortcuts import render, get_object_or_404, redirect
from .models import Season, Team, Member, ScoringRule, SabhaSession, ScoreEntry, GameScore


def healthz(request):
    return HttpResponse("", status=200)


def leaderboard(request):
    season = Season.objects.filter(is_active=True).order_by('-created_at').first() or Season.objects.order_by('-created_at').first()
    if not season:
        return render(request, 'tracker/leaderboard.html', {'season': None})

    teams = list(Team.objects.filter(season=season).order_by('name'))
    sessions = list(SabhaSession.objects.filter(season=season).order_by('week_number'))

    # 1 query for ALL rule scores across the entire season (grouped by session + team)
    rule_sums = (
        ScoreEntry.objects.filter(session__season=season)
        .values('session_id', 'team_id')
        .annotate(total=Sum('points_snapshot'))
    )
    rule_by_cell = {(r['session_id'], r['team_id']): (r['total'] or 0) for r in rule_sums}

    # 1 query for ALL game scores across the entire season (grouped by session + team)
    game_sums = (
        GameScore.objects.filter(session__season=season)
        .values('session_id', 'team_id')
        .annotate(total=Sum('points'))
    )
    game_by_cell = {(g['session_id'], g['team_id']): (g['total'] or 0) for g in game_sums}

    # Compute overall totals in Python memory (0 extra queries)
    team_rule_totals = defaultdict(int)
    team_game_totals = defaultdict(int)
    for (s_id, t_id), pts in rule_by_cell.items():
        team_rule_totals[t_id] += pts
    for (s_id, t_id), pts in game_by_cell.items():
        team_game_totals[t_id] += pts

    team_totals = []
    for team in teams:
        r_pts = team_rule_totals[team.id]
        g_pts = team_game_totals[team.id]
        team_totals.append({
            'team': team,
            'rule_pts': r_pts,
            'game_pts': g_pts,
            'total': r_pts + g_pts,
        })
    team_totals.sort(key=lambda x: x['total'], reverse=True)

    # Build weekly rows in Python memory (0 extra queries)
    weekly_rows = []
    for session in sessions:
        scores = []
        for team in teams:
            r_pts = rule_by_cell.get((session.id, team.id), 0)
            g_pts = game_by_cell.get((session.id, team.id), 0)
            scores.append({
                'rule_pts': r_pts,
                'game_pts': g_pts,
                'total': r_pts + g_pts,
            })
        weekly_rows.append({
            'session': session,
            'scores': scores,
        })

    return render(request, 'tracker/leaderboard.html', {
        'season': season,
        'teams': teams,
        'team_totals': team_totals,
        'weekly_rows': weekly_rows,
    })


def sabha_detail(request, sabha_id):
    session = get_object_or_404(SabhaSession.objects.select_related('season'), id=sabha_id)
    teams = list(Team.objects.filter(season=session.season).order_by('name'))

    # 1 query for all entries in this Sabha (including member details)
    entries = list(
        ScoreEntry.objects.filter(session=session)
        .select_related('member')
    )

    # Compute unique rule snapshots in Python (0 extra queries)
    seen_rules = set()
    rule_snapshots = []
    for e in entries:
        key = (e.rule_name_snapshot, e.points_snapshot)
        if key not in seen_rules:
            seen_rules.add(key)
            rule_snapshots.append({
                'rule_name_snapshot': e.rule_name_snapshot,
                'points_snapshot': e.points_snapshot,
            })
    rule_snapshots.sort(key=lambda x: x['rule_name_snapshot'])

    active_rules = (
        list(ScoringRule.objects.filter(season=session.season, is_active=True).order_by('order', 'id'))
        if not rule_snapshots else []
    )

    # 1 query for all game scores in this Sabha
    games_by_team = {
        g.team_id: g for g in GameScore.objects.filter(session=session)
    }

    # Group entries by team in memory
    entries_by_team = defaultdict(list)
    for e in entries:
        entries_by_team[e.team_id].append(e)

    team_breakdowns = []
    for team in teams:
        t_entries = entries_by_team[team.id]
        game_obj = games_by_team.get(team.id)
        game_pts = game_obj.points if game_obj else 0

        member_map = {}
        for e in t_entries:
            if e.member_id not in member_map:
                member_map[e.member_id] = {
                    'member': e.member,
                    'rules': [],
                    'subtotal': 0,
                }
            member_map[e.member_id]['rules'].append(e)
            member_map[e.member_id]['subtotal'] += e.points_snapshot

        member_rows = sorted(member_map.values(), key=lambda x: x['member'].name)
        rule_total = sum(r['subtotal'] for r in member_rows)

        team_breakdowns.append({
            'team': team,
            'member_rows': member_rows,
            'rule_total': rule_total,
            'game': game_obj,
            'game_pts': game_pts,
            'grand_total': rule_total + game_pts,
        })

    return render(request, 'tracker/sabha_detail.html', {
        'session': session,
        'rule_snapshots': rule_snapshots,
        'active_rules': active_rules,
        'team_breakdowns': team_breakdowns,
    })


@login_required
def add_sabha(request):
    season = Season.objects.filter(is_active=True).first() or Season.objects.first()
    if not season:
        messages.error(request, "No active season found.")
        return redirect('leaderboard')

    last_week = SabhaSession.objects.filter(season=season).aggregate(m=Max('week_number'))['m'] or 0
    next_week = last_week + 1

    if request.method == 'POST':
        week_number = request.POST.get('week_number')
        date = request.POST.get('date')
        title = request.POST.get('title', '').strip()

        if SabhaSession.objects.filter(season=season, week_number=week_number).exists():
            messages.error(request, f"Sabha {week_number} already exists.")
        else:
            SabhaSession.objects.create(
                season=season,
                week_number=int(week_number),
                date=date,
                title=title,
            )
            messages.success(request, f"Sabha {week_number} added successfully!")
            return redirect('leaderboard')

    return render(request, 'tracker/add_sabha.html', {
        'season': season,
        'next_week': next_week,
    })


@login_required
def score_entry(request):
    season = Season.objects.filter(is_active=True).first() or Season.objects.first()
    if not season:
        messages.error(request, "No active season found. Create one in Manage.")
        return redirect('leaderboard')

    sessions = list(SabhaSession.objects.filter(season=season).order_by('week_number'))
    teams = list(Team.objects.filter(season=season).order_by('name'))
    rules = list(ScoringRule.objects.filter(season=season, is_active=True).order_by('order', 'id'))

    selected_session_id = request.GET.get('session')
    if selected_session_id:
        selected_session = next((s for s in sessions if str(s.id) == str(selected_session_id)), None)
        if not selected_session:
            selected_session = get_object_or_404(SabhaSession, id=selected_session_id)
    else:
        selected_session = sessions[0] if sessions else None

    selected_team_id = request.GET.get('team')
    if selected_team_id:
        selected_team = next((t for t in teams if str(t.id) == str(selected_team_id)), None)
        if not selected_team:
            selected_team = get_object_or_404(Team, id=selected_team_id)
    else:
        selected_team = teams[0] if teams else None

    members = list(Member.objects.filter(team=selected_team, is_active=True).order_by('role', 'name')) if selected_team else []

    if request.method == 'POST' and selected_session and selected_team:
        if selected_session.is_locked:
            messages.error(request, f"Sabha {selected_session.week_number} is locked.")
        else:
            ScoreEntry.objects.filter(session=selected_session, team=selected_team).delete()
            entries_to_create = []
            for member in members:
                for rule in rules:
                    field_name = f"m_{member.id}_r_{rule.id}"
                    if request.POST.get(field_name) == 'on':
                        entries_to_create.append(ScoreEntry(
                            session=selected_session,
                            team=selected_team,
                            member=member,
                            rule=rule,
                            rule_name_snapshot=rule.name,
                            points_snapshot=rule.points,
                        ))
            ScoreEntry.objects.bulk_create(entries_to_create)

            game_name = request.POST.get('game_name', 'Sabha Game').strip() or 'Sabha Game'
            game_points_raw = request.POST.get('game_points', '0').strip()
            game_points = int(game_points_raw) if game_points_raw else 0
            game_notes = request.POST.get('game_notes', '').strip()

            GameScore.objects.update_or_create(
                session=selected_session,
                team=selected_team,
                defaults={
                    'game_name': game_name,
                    'points': game_points,
                    'notes': game_notes,
                }
            )

            messages.success(
                request,
                f"Saved scores & game points for {selected_team.name} — Sabha {selected_session.week_number}!"
            )
            return redirect(f"/score-entry/?session={selected_session.id}&team={selected_team.id}")

    existing = set()
    game_score = None
    if selected_session and selected_team:
        for m_id, r_name in ScoreEntry.objects.filter(
            session=selected_session, team=selected_team
        ).values_list('member_id', 'rule_name_snapshot'):
            existing.add((m_id, r_name))
        game_score = GameScore.objects.filter(session=selected_session, team=selected_team).first()

    matrix = []
    for member in members:
        rule_states = []
        for rule in rules:
            rule_states.append({
                'rule': rule,
                'checked': (member.id, rule.name) in existing,
            })
        matrix.append({'member': member, 'rule_states': rule_states})

    return render(request, 'tracker/score_entry.html', {
        'season': season,
        'sessions': sessions,
        'teams': teams,
        'rules': rules,
        'selected_session': selected_session,
        'selected_team': selected_team,
        'matrix': matrix,
        'game_score': game_score,
    })


@login_required
def manage(request):
    season = Season.objects.filter(is_active=True).order_by('-created_at').first() or Season.objects.order_by('-created_at').first()

    if request.method == 'POST' and season:
        action = request.POST.get('action')

        # --- Teams ---
        if action == 'rename_team':
            team = get_object_or_404(Team, id=request.POST.get('team_id'), season=season)
            new_name = request.POST.get('name', '').strip()
            if new_name:
                team.name = new_name
                team.save()
                messages.success(request, f"Team renamed to {new_name}.")

        elif action == 'add_team':
            name = request.POST.get('name', '').strip()
            if name:
                Team.objects.get_or_create(season=season, name=name)
                messages.success(request, f"Team '{name}' added.")

        # --- Members ---
        elif action == 'add_member':
            team = get_object_or_404(Team, id=request.POST.get('team_id'), season=season)
            name = request.POST.get('name', '').strip()
            role = request.POST.get('role', 'MEMBER')
            if name:
                Member.objects.create(team=team, name=name, role=role, is_active=True)
                messages.success(request, f"Added {name} to {team.name}.")

        elif action == 'update_member':
            member = get_object_or_404(Member, id=request.POST.get('member_id'), team__season=season)
            member.name = request.POST.get('name', member.name).strip() or member.name
            member.role = request.POST.get('role', member.role)
            new_team_id = request.POST.get('team_id')
            if new_team_id:
                member.team = get_object_or_404(Team, id=new_team_id, season=season)
            member.save()
            messages.success(request, f"Updated {member.name}.")

        elif action == 'toggle_member':
            member = get_object_or_404(Member, id=request.POST.get('member_id'), team__season=season)
            member.is_active = not member.is_active
            member.save()
            state = "reactivated" if member.is_active else "deactivated (past scores preserved)"
            messages.info(request, f"{member.name} {state}.")

        # --- Scoring Rules ---
        elif action == 'add_rule':
            name = request.POST.get('name', '').strip()
            points = request.POST.get('points', '0').strip()
            order = request.POST.get('order', '0').strip()
            if name:
                ScoringRule.objects.create(
                    season=season,
                    name=name,
                    points=int(points or 0),
                    order=int(order or 0),
                    is_active=True,
                )
                messages.success(request, f"Rule '{name}' added.")

        elif action == 'update_rule':
            rule = get_object_or_404(ScoringRule, id=request.POST.get('rule_id'), season=season)
            rule.name = request.POST.get('name', rule.name).strip() or rule.name
            rule.points = int(request.POST.get('points', rule.points) or 0)
            rule.order = int(request.POST.get('order', rule.order) or 0)
            rule.save()
            messages.success(request, f"Updated rule '{rule.name}'.")

        elif action == 'toggle_rule':
            rule = get_object_or_404(ScoringRule, id=request.POST.get('rule_id'), season=season)
            rule.is_active = not rule.is_active
            rule.save()
            state = "enabled" if rule.is_active else "disabled"
            messages.info(request, f"Rule '{rule.name}' {state}.")

        # --- Sabhas ---
        elif action == 'update_sabha':
            sabha = get_object_or_404(SabhaSession, id=request.POST.get('sabha_id'), season=season)
            sabha.date = request.POST.get('date') or sabha.date
            sabha.title = request.POST.get('title', '').strip()
            sabha.save()
            messages.success(request, f"Updated Sabha {sabha.week_number}.")

        elif action == 'toggle_sabha_lock':
            sabha = get_object_or_404(SabhaSession, id=request.POST.get('sabha_id'), season=season)
            sabha.is_locked = not sabha.is_locked
            sabha.save()
            state = "locked" if sabha.is_locked else "unlocked"
            messages.info(request, f"Sabha {sabha.week_number} {state}.")

        elif action == 'add_sabha':
            week_number = request.POST.get('week_number')
            date = request.POST.get('date')
            title = request.POST.get('title', '').strip()
            if SabhaSession.objects.filter(season=season, week_number=week_number).exists():
                messages.error(request, f"Sabha {week_number} already exists.")
            else:
                SabhaSession.objects.create(
                    season=season,
                    week_number=int(week_number),
                    date=date,
                    title=title,
                )
                messages.success(request, f"Sabha {week_number} added.")

        tab = request.POST.get('tab', 'teams')
        return redirect(f"/manage/?tab={tab}")

    active_tab = request.GET.get('tab', 'teams')
    teams, members, rules, sabhas = [], [], [], []
    last_week = 0

    if season:
        if active_tab == 'teams':
            teams = list(Team.objects.filter(season=season).order_by('name'))
            members = list(Member.objects.filter(team__season=season).select_related('team').order_by('-is_active', 'team__name', 'role', 'name'))
        elif active_tab == 'rules':
            rules = list(ScoringRule.objects.filter(season=season).order_by('order', 'id'))
        elif active_tab == 'sabhas':
            sabhas = list(SabhaSession.objects.filter(season=season).order_by('week_number'))
            last_week = max((s.week_number for s in sabhas), default=0)

    return render(request, 'tracker/manage.html', {
        'season': season,
        'teams': teams,
        'members': members,
        'rules': rules,
        'sabhas': sabhas,
        'next_week': last_week + 1,
        'active_tab': active_tab,
        'role_choices': Member.ROLE_CHOICES,
    })