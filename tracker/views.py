from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db.models import Sum, Max
from django.shortcuts import render, get_object_or_404, redirect
from .models import Season, Team, Member, ScoringRule, SabhaSession, ScoreEntry, GameScore
from django.http import HttpResponse

def healthz(request):
    return HttpResponse("", status=200)

def leaderboard(request):
    seasons = Season.objects.all().order_by('-created_at')
    season = seasons.filter(is_active=True).first() or seasons.first()

    if not season:
        return render(request, 'tracker/leaderboard.html', {'season': None})

    teams = Team.objects.filter(season=season).order_by('name')
    sessions = SabhaSession.objects.filter(season=season).order_by('week_number')

    team_totals = []
    for team in teams:
        rule_pts = ScoreEntry.objects.filter(
            session__season=season, team=team
        ).aggregate(total=Sum('points_snapshot'))['total'] or 0
        game_pts = GameScore.objects.filter(
            session__season=season, team=team
        ).aggregate(total=Sum('points'))['total'] or 0
        team_totals.append({
            'team': team,
            'rule_pts': rule_pts,
            'game_pts': game_pts,
            'total': rule_pts + game_pts,
        })
    team_totals.sort(key=lambda x: x['total'], reverse=True)

    weekly_rows = []
    for session in sessions:
        scores = []
        for team in teams:
            r_pts = ScoreEntry.objects.filter(
                session=session, team=team
            ).aggregate(total=Sum('points_snapshot'))['total'] or 0
            g_pts = GameScore.objects.filter(
                session=session, team=team
            ).aggregate(total=Sum('points'))['total'] or 0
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
    session = get_object_or_404(SabhaSession, id=sabha_id)
    teams = Team.objects.filter(season=session.season).order_by('name')

    entries = ScoreEntry.objects.filter(session=session)
    rule_snapshots = (
        entries.values('rule_name_snapshot', 'points_snapshot')
        .distinct()
        .order_by('rule_name_snapshot')
    )
    active_rules = ScoringRule.objects.filter(season=session.season, is_active=True).order_by('order', 'id')

    team_breakdowns = []
    for team in teams:
        t_entries = entries.filter(team=team).select_related('member')
        game_obj = GameScore.objects.filter(session=session, team=team).first()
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

    sessions = SabhaSession.objects.filter(season=season).order_by('week_number')
    teams = Team.objects.filter(season=season).order_by('name')
    rules = ScoringRule.objects.filter(season=season, is_active=True).order_by('order', 'id')

    selected_session_id = request.GET.get('session') or (sessions.first().id if sessions.exists() else None)
    selected_team_id = request.GET.get('team') or (teams.first().id if teams.exists() else None)

    selected_session = get_object_or_404(SabhaSession, id=selected_session_id) if selected_session_id else None
    selected_team = get_object_or_404(Team, id=selected_team_id) if selected_team_id else None

    members = Member.objects.filter(team=selected_team, is_active=True).order_by('role', 'name') if selected_team else []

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
        for entry in ScoreEntry.objects.filter(session=selected_session, team=selected_team):
            existing.add((entry.member_id, entry.rule_name_snapshot))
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
    seasons = Season.objects.all().order_by('-created_at')
    season = seasons.filter(is_active=True).first() or seasons.first()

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

    teams = Team.objects.filter(season=season).order_by('name') if season else []
    members = Member.objects.filter(team__season=season).select_related('team').order_by('-is_active', 'team__name', 'role', 'name') if season else []
    rules = ScoringRule.objects.filter(season=season).order_by('order', 'id') if season else []
    sabhas = SabhaSession.objects.filter(season=season).order_by('week_number') if season else []
    last_week = sabhas.aggregate(m=Max('week_number'))['m'] if sabhas else 0

    return render(request, 'tracker/manage.html', {
        'season': season,
        'teams': teams,
        'members': members,
        'rules': rules,
        'sabhas': sabhas,
        'next_week': (last_week or 0) + 1,
        'active_tab': request.GET.get('tab', 'teams'),
        'role_choices': Member.ROLE_CHOICES,
    })