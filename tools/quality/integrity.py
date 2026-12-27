"""Run focused, assertion-bearing existing workflows mapped to INT01-INT15."""
import argparse,contextlib,hashlib,json,os,subprocess,sys,time
from datetime import datetime,timezone
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
def node(file,name):return 'tests/'+file+'.py::test_'+name
E=lambda name:node('test_expenses',name)
D=lambda name:node('test_dashboard',name)
R=lambda name:node('test_recommendations',name)
SCENARIOS={
'INT-01':('Account ownership and unauthorized objects',[E('cross_user_and_malformed_resource_access_is_rejected'),E('http_cross_user_posts_do_not_trust_submitted_identity'),R('ownership_blocks_pages_generation_detail_decisions_and_feedback')]),
'INT-02':('Period isolation',[E('unexpected_spending_is_month_scoped_and_retry_payload_is_checked'),node('test_budget_periods','user_cannot_edit_or_select_another_users_period'),R('as_of_filters_future_records_without_claiming_historical_checkin_states')]),
'INT-03':('Income allocations savings and unallocated reconciliation',[D('savings_and_unallocated_funds_never_double_count_saved_plan'),E('summary_pending_is_unknown_and_funds_additions_are_not_spending')]),
'INT-04':('Confirmed plan and generated schedule',[E('schedule_conserves_each_monthly_allocation_and_uses_canonical_dates'),E('confirmation_and_schedule_roll_back_together_and_allow_retry'),E('scheduler_fills_missing_task_but_rejects_mismatched_history'),E('schedule_retry_preserves_transactions_adjustments_and_original_snapshot')]),
'INT-05':('Planned purchases and actual spending',[E('multiple_planned_records_aggregate_against_current_limit'),E('actuals_are_multiple_transactions_with_payload_checked_retries')]),
'INT-06':('Unexpected spending',[E('unexpected_spending_is_month_scoped_and_retry_payload_is_checked'),D('checkins_unexpected_and_funds_additions_update_real_dashboard_correctly')]),
'INT-07':('Smart Check-in duplicate safety',[E('confirming_the_duplicate_adds_exactly_one_copy_and_is_single_use'),E('confirmation_is_durable_against_replayed_cookie_and_copies_saved_values'),E('no_expense_is_explicit_repeat_safe_and_cannot_hide_actuals')]),
'INT-08':('Edits deletion downstream consistency',[E('history_edit_updates_real_dashboard_totals_and_preserves_budget'),E('deleting_final_planned_record_resets_to_pending_and_derives_unrecorded')]),
'INT-09':('History Dashboard statistics reconciliation',[E('history_separates_range_actual_from_all_task_actual'),D('checkins_unexpected_and_funds_additions_update_real_dashboard_correctly'),D('explicit_no_expense_and_recorded_status_enable_known_balance_only_when_complete')]),
'INT-10':('Recommendation completeness and financial read-only behavior',[R('accept_and_reject_only_change_recommendation_status'),R('funds_added_never_inflate_spending_transactions_categories_or_coverage'),R('missing_schedule_and_missing_checkins_are_never_known_zero')]),
'INT-11':('Whole VND rounding large boundaries',[E('integer_bigint_schedule_survives_database_round_trip'),E('scheduling_handles_leap_year_single_day_and_partial_weeks'),node('test_schema_constraints','allocation_amount_and_plan_savings_bounds')]),
'INT-12':('Atomicity rollback invalid input',[E('confirmation_and_schedule_roll_back_together_and_allow_retry'),E('scheduler_failure_is_atomic'),R('generation_rollback_preserves_finances_and_all_recommendations')]),
'INT-13':('Restart and durable persistence',[node('test_pa4_integration','build3_customized_budget_to_checkin_history_dashboard_and_restart')]),
'INT-14':('Concurrent operations and retries',[E('concurrent_expense_retries_share_one_persisted_record'),'tests/test_expense_postgres_concurrency.py']),
'INT-15':('Localization and month boundary consistency',[E('scheduling_handles_leap_year_single_day_and_partial_weeks'),E('expense_checkin_actions_use_current_workspace_language'),'tests/test_i18n.py']),
}
def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--output',type=Path,required=True);parser.add_argument('--max-seconds',type=int,default=900);a=parser.parse_args()
    out=a.output.resolve();assert out.is_relative_to((ROOT/'instance').resolve());out.mkdir(parents=True,exist_ok=False)
    os.environ.update(DATABASE_URL='sqlite://',PYTHON_DOTENV_DISABLED='1',FLASK_SKIP_DOTENV='1',FLASK_SECRET_KEY='synthetic-isolated-quality-only',PYTHONDONTWRITEBYTECODE='1')
    for key in ['TEST_DATABASE_URL','TEST_MIGRATION_DATABASE_URL','TEST_SCHEMA_MODE']:os.environ.pop(key,None)
    import pytest
    sha=subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT).decode().strip();started=datetime.now(timezone.utc).isoformat();t=time.monotonic();results=[]
    selectors=list(dict.fromkeys(n for _,nodes in SCENARIOS.values() for n in nodes))+['tests/system/test_quality_security.py','tests/test_production.py']
    source={p.relative_to(ROOT).as_posix():hashlib.sha256(p.read_bytes()).hexdigest() for directory in ['app','tests'] for p in (ROOT/directory).rglob('*.py')}
    class Recorder:
        def pytest_runtest_logreport(self,report):
            if report.when=='call' or (report.when=='setup' and report.outcome in {'failed','skipped'}):
                results.append({'nodeid':report.nodeid,'outcome':report.outcome,'phase':report.when,'duration_seconds':report.duration,'timestamp_utc':datetime.now(timezone.utc).isoformat()})
                (out/'test-events.json').write_text(json.dumps(results,indent=2),encoding='utf-8')
                if time.monotonic()-t>a.max_seconds:pytest.exit('Quality test timebox reached; preserve completed evidence',returncode=2)
    with (out/'execution.log').open('w',encoding='utf-8') as log,contextlib.redirect_stdout(log),contextlib.redirect_stderr(log):
        code=pytest.main(['-q','-p','no:cacheprovider','--basetemp',str(out/'temp'),'--junitxml',str(out/'results.xml'),*selectors],plugins=[Recorder()])
    assert all(hashlib.sha256((ROOT/name).read_bytes()).hexdigest()==h for name,h in source.items()),'Consumed application/test source changed'
    mapping=[]
    for key,(title,needles) in SCENARIOS.items():
        matched=[r for r in results if any(r['nodeid']==n or r['nodeid'].startswith(n+'[') or r['nodeid'].startswith(n+'::') for n in needles)]
        status='FAIL' if any(r['outcome']=='failed' for r in matched) else 'PARTIALLY VERIFIED' if any(r['outcome']=='skipped' for r in matched) else 'PASS' if matched else 'NOT EXECUTED'
        mapping.append({'scenario':key,'title':title,'status':status,'passed':sum(r['outcome']=='passed' for r in matched),'failed':sum(r['outcome']=='failed' for r in matched),'skipped':sum(r['outcome']=='skipped' for r in matched),'evidence_nodeids':[r['nodeid'] for r in matched],'limitation':'PostgreSQL-specific concurrency is NOT VERIFIED; SQLite threaded retry test is separate' if key=='INT-14' else 'These are automated assertion-bearing service/DB/HTTP/rendered workflows, not human manual executions'})
    summary={'source_sha':sha,'application_git_tree':subprocess.check_output(['git','rev-parse',sha+':app'],cwd=ROOT).decode().strip(),'executor':'Codex automated execution','started_at_utc':started,'finished_at_utc':datetime.now(timezone.utc).isoformat(),'elapsed_seconds':time.monotonic()-t,'pytest_exit':int(code),'python':sys.version.split()[0],'database':'Disposable SQLite; TEST_DATABASE_URL and TEST_MIGRATION_DATABASE_URL unset','counts':{k:sum(r['outcome']==k for r in results) for k in ['passed','failed','skipped']},'scenarios':mapping,'note':'Scenario mappings overlap; do not sum their case counts as unique tests. No new coverage measurement is implied.'}
    (out/'summary.json').write_text(json.dumps(summary,indent=2),encoding='utf-8');(out/'sources.json').write_text(json.dumps(source,indent=2),encoding='utf-8');print(json.dumps(summary,indent=2))
    return int(code)
if __name__=='__main__':raise SystemExit(main())
