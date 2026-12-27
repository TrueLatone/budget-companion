# PA5 financial intelligence

Group 10 · Tiết Trọng Khiêm · 27 December 2026

This addendum extends the [public Vision summary](functional-requirements.md) and [use-case index](use-case-index.md). The original Vision and UCS files are unavailable in this checkout. The four features have no dedicated model links in the index. These are proposed extensions to existing flows. The inventory stays at 38 features and 31 use cases. Thresholds and intervals below are implementation choices for PM review.

## UC22 monthly overview with UC07 preferences and UC06 period selection

**F32**. On a Dashboard request, use the selected owner's monthly Dashboard summary. Compare recorded planned and unexpected purchases with the sum of confirmed allocations. Exclude savings and added funds. Recorded purchases can trigger an alert even while some tasks are unresolved. The label identifies recorded spending.

- No preference row defaults to enabled. A disabled preference, missing allocation, draft or no spending yields no alert.
- Use integer comparisons. At least 80% but below the limit gives a warning. Equality means reached. Spending above the limit means exceeded, including positive spending against a confirmed zero limit.
- Editing a purchase or switching months changes the result on the next request. No mail, worker or new notification record.

## UC23 spending tips with UC25 data checks

**F14**. Read the selected owner's expenses from the tracking start through the selected cutoff. Require F18 readiness and no malformed transactions. Group real planned and unexpected purchases by category identity and weekday. Three distinct dates in one group establish a repeat. Multiple purchases on one day count as one occurrence and their values are summed. Ignore repeated record IDs. Show category, weekday, dates, count and total in descending value order. A resolved zero month, insufficient history and sufficient history without a repeat have separate messages.

**F15**. Estimate only for today's cutoff in the current Vietnam calendar month before its final day. Require tracking from day one, confirmed allocations, a ready schedule, no unresolved elapsed tasks or invalid rows, and recorded spending or explicit no-expense evidence. The immediately preceding month must belong to the same owner, cover the full month and pass the closed F19 review. Require F18 readiness for positive history. A fully resolved zero month is an explicit exception for the rate only. Missing data and duplicate IDs suppress the forecast.

Estimated total = recorded purchases + round-half-up(previous spending × remaining days / previous calendar days). Round once to whole VND. Show the signed difference against confirmed allocations, the inputs and uncertainty. This one-month estimate cannot account for irregular bills. The current month's separate F18 eligibility for recommendations remains unchanged.

## UC26 review influencing UC23 and UC24 explanations

**F20**. When there is a personalized category proposal, require F18 readiness in both periods, clean transactions and a fully reviewed immediately preceding month. Use its plan-fit rating, ignoring free text. For P1 and P2 proposals, recommend checking the category every seven days next month after ratings 1–2, or every fourteen days after 4–5. A neutral or missing rating or unusable history leaves the ordinary month-end review. Early signals have no adapted schedule.

The follow-up becomes part of the finding, suggestion and saved proposal fingerprint. Changing the schedule invalidates the earlier recommendation snapshot. Existing P0 protection, P1 minimum, savings feasibility, acceptance checks and read-only behavior still apply. A rating belongs to a budget period. The model has no rating timestamp, so historical analysis uses the latest stored rating for that prior period.

## Verification and demo

Use the isolated environments in the [project README](../../README.md) and [KAN-100 instructions](../../tools/system-tests/README.md). No migration or additional dependency is required. The [feature mapping](../../tools/system-tests/feature-traceability.csv) identifies automated cases.

1. Open the synthetic July Dashboard. Edit the train purchase so the combined total moves from just below 80% to 80%, then the limit and one VND over. Compare the muted account.
2. Open October spending tips. Show Category 0 on four Thursdays totaling 104,000 VND. Contrast with transactions concentrated on one day.
3. Open November 15. October's 310,000 VND over 31 days adds 150,000 VND to the recorded 610,000 VND. The estimate exceeds the 600,000 VND allocation by 160,000 VND.
4. Compare identical October purchases after September plan ratings of 2 and 5. Show seven and fourteen days respectively. The synthetic financial snapshot stays unchanged.

The runner discards its accounts after each run. Use the captured screenshots for a presentation or rerun the two intelligence specs. February cannot satisfy the existing 30-day F18 rule. A nonzero February therefore cannot supply the March rate or an adapted schedule. No changes to F18 or shared-living features are included.
