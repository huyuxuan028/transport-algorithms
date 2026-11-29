"""Build an offline, printable slide deck from audited full-suite results."""
import argparse
import base64
import csv
import html
import json
from pathlib import Path


def build(results, refinement=None):
    totals = json.loads((results/'totals.json').read_bytes())
    audit = json.loads((results/'analysis/audit_totals.json').read_bytes())
    if totals['pairs'] != 100 or audit['schedules'] != 200 or audit['feasible'] != 200:
        raise ValueError('Deck requires a completed, audited 100-pair study')
    groups = list(csv.DictReader((results/'analysis/size_groups.csv').open(encoding='utf-8')))
    def chart(name):
        encoded = base64.b64encode((results/'analysis'/name).read_bytes()).decode('ascii')
        return f'<img alt="{html.escape(name)}" src="data:image/png;base64,{encoded}">'
    def money(value):
        return f'{value:,.2f}'
    table = '<table><tr><th>Arm</th><th>Operating EUR</th><th>Penalty EUR</th><th>Total EUR</th><th>Zero penalty</th></tr>'
    for arm, label in [('original','Original GA'), ('relocate_only','GA + relocate')]:
        data = totals[arm]
        table += f'<tr><td>{label}</td><td>{money(data["mean_real_cost_eur"])}</td><td>{money(data["mean_penalty_eur"])}</td><td>{money(data["mean_total_eur"])}</td><td>{data["zero_penalty"]}/100</td></tr>'
    table += '</table>'
    group_table = '<table><tr><th>Addresses</th><th>Relocate wins / ties / losses</th><th>Zero penalty: original / relocate</th></tr>'
    for group in groups:
        group_table += f'<tr><td>{group["customers"]}</td><td>{group["relocate_wins"]} / {group["ties"]} / {group["relocate_losses"]}</td><td>{group["original_zero_penalty"]} / {group["relocate_zero_penalty"]}</td></tr>'
    group_table += '</table>'
    slides = [
        ('Budapest delivery scheduling', '<p class="lead">A fixed heterogeneous fleet. Multiple depot tours. One finite workday.</p><div class="metrics"><div><b>100</b>frozen instances</div><div><b>200</b>validated schedules</div><div><b>150–249</b>addresses per case</div></div><p>Original GA versus GA with cross-trip relocation · search seed 0</p>',
         '开场先讲问题和实验范围。100 个实例不等于 100 个搜索随机种子；这是同一母数据的相关子集。'),
        ('Four repositories, one review path', '<ul><li><a href="https://github.com/huyuxuan028/transport-algorithms">transport-algorithms</a> — solver, evaluator, roads and experiments</li><li><a href="https://github.com/huyuxuan028/transport-generator">transport-generator</a> — original generator and schemas</li><li><a href="https://github.com/huyuxuan028/transport-findings">transport-findings</a> — research and formulation</li><li><a href="https://github.com/xsilentkiller/industrial-transport">industrial-transport</a> — PSO team and shared source input</li></ul><p>Documented contributions: HU — road integration and audits; Subhan — soft-stop repair and GA experiments; Dorina — cost separation.</p><p class="small">Peer review, source reading and presentation rehearsal still require the team.</p>',
         '打开仓库索引，展示真实提交。不要把准备好的分工表说成已经完成了互审。'),
        ('The exact model we evaluated', '<div class="columns"><div><h2>Hard rules</h2><ul><li>Every indivisible order exactly once</li><li>Fixed 2 Caddy + 2 Sprinter + 1 MAN</li><li>Payload and buffered volume</li><li>At most 50 stops per depot tour</li><li>Sequential trips; final return ≤ 960 min</li></ul></div><div><h2>Objective</h2><p>Fuel + wages + maintenance<br><strong>+ EUR 2,000 per missing stop below 10</strong></p><p>First 480 min at regular pay; then double pay.</p><p class="small">Penalties are search scores, not cash savings. No 3D packing, rest rules, traffic or truck-access model.</p></div></div>',
         '16 小时是当前实验模型，不等于真实司机工时合规。最低十站是软约束，最多五十站是硬约束。'),
        ('Why this algorithm looks this way', '<div class="pipeline">Permutation + allocation → DP Split → 2-opt + repair → schedule → validate</div><ul><li>Separate physical-vehicle allocation preserves fleet identity.</li><li>Split chooses contiguous boundaries, prioritizing stop shortfall then distance.</li><li>Tournament selection, order crossover, mutation and two elites.</li><li>Relocation moves one customer across trips, reschedules vehicles and accepts a strictly lower total score.</li></ul><p class="small">Research audit: Prins (2004, 2009), Vidal (2014, 2022), Hvattum (2025). This is a simplified educational GA, not a reproduction of HGS. Full reading status is recorded in REFERENCES.md.</p>',
         '每个人要能解释自己的机制。Split 只对固定访问序列进行分段，不是整个问题的全局最优，也不精确优化工资成本。'),
        ('A controlled paired protocol', '<ul><li>Same frozen instance, initial schedule, search seed and evaluator within every pair.</li><li>Population 32; up to 200 generations; cap 6,032 combined counted operations.</li><li>One candidate evaluation or relocation trial consumes one count; swap disabled.</li><li>Checkpoints reused only after fingerprint, input and schedule checks.</li><li>All final routes and costs revalidated; every history checked for monotone incumbents.</li></ul><p class="small">Operation costs differ. Runtime records from mixed parallel batches are descriptive. This is a comparison of search configurations, including how each spends its budget.</p>',
         '强调这不是等时实验。重用结果不是重新跑了一遍，核验与执行要分开说。'),
        ('All 100 pairs are complete', f'<div class="metrics"><div><b>{totals["wins"]}</b>relocate wins</div><div><b>{totals["ties"]}</b>ties</div><div><b>{totals["losses"]}</b>relocate losses</div></div>{table}{group_table}<p class="small">Both arms: 100/100 hard-feasible. Group results matter more than a blanket operator claim.</p>',
         '先说 200 个最终方案都通过硬约束，再解释各规模的胜负。运营费与软惩罚分开，不把分数下降称为节省了现金。'),
        ('Convergence depends on instance scale', chart('convergence.png')+f'<p class="small">Original flat from initialization: {audit["original_flat"]}/100; relocate: {audit["relocate_flat"]}/100. Each curve uses its own generation-0 start and carries incumbents forward on the same count grid.</p>',
         '曲线不升由精英保留保证，不等于收敛到最优。观察下降发生在哪个规模，以及何时停滞。'),
        ('Final quality across all cases', chart('objectives.png')+'<p class="small">Logarithmic total-objective axis. Adjacent cases share source data; no statistical independence or optimality gap is claimed.</p>',
         '说明纵轴含惩罚且是对数轴。不能拿这一组费用直接与另一约束下的 PSO 报告相比。'),
        ('What is ready — and what needs joint work', '<div class="columns"><div><h2>Ready to inspect</h2><ul><li>100 matched pairs with validated routes</li><li>Regenerable audit, tables and plots</li><li>Research/design records and repository index</li><li>Offline slide deck with evidence links</li></ul></div><div><h2>Before final acceptance</h2><ul><li>Unify GA–PSO rules: reserve, stop limits and penalties currently differ</li><li>Obtain matched PSO outputs and revalidate them</li><li>Repeat full suite across search seeds</li><li>Peer review and rehearse; confirm real operating constraints</li></ul></div></div><p class="small">Source: industrial-transport README and data/road_ga/params.json inspected 2026-11-29. No new GA–PSO superiority claim.</p>',
         '老师的协作要求不能靠文档虚构。当前完成的是 GA 内部实验；跨组规则统一、互审和排练仍需要真实协作。')]
    if refinement is not None:
        progress = json.loads((refinement/'progress.json').read_bytes())
        if progress['pending'] or progress['failed'] or progress['completed'] != progress['planned']:
            raise ValueError('Refinement experiment must complete before presenting results')
        config = json.loads((refinement/'run_config.json').read_bytes())
        with (refinement/'aggregates.csv').open(encoding='utf-8',newline='') as stream:
            refined = list(csv.DictReader(stream))
        methods = config['arms']
        names = dict(random='Random',ga='GA',ga_relocate='GA + relocate',
                     ga_dissolve='GA + dissolve',ga_relocate_dissolve='GA + both')
        lookup = {(int(row['case']),row['arm']):row for row in refined}
        comparison = '<table><tr><th>Addresses</th>'+''.join(f'<th>{names[m]}</th>' for m in methods)+'</tr>'
        for case in config['cases']:
            comparison += f'<tr><td>{250 if case==250 else 150+case}</td>'
            for method in methods:
                row = lookup[case,method]
                comparison += f'<td>{float(row["mean_total_eur"]):,.0f}</td>'
            comparison += '</tr>'
        comparison += '</table>'
        def refined_chart(name):
            encoded = base64.b64encode((refinement/'figures'/name).read_bytes()).decode('ascii')
            return f'<img alt="{html.escape(name)}" src="data:image/png;base64,{encoded}">'
        additions = [
            ('Iteration: eliminate a whole short trip',
             '<div class="pipeline">Remove one short trip → insert every customer elsewhere → fully validate → accept lower score</div><ul><li>A single move can increase penalty before the source trip disappears.</li><li>The atomic move crosses this barrier while preserving the feasible incumbent.</li><li>Four deterministic insertion orders; capacity, reserve, stop and horizon checks.</li><li>Fixed operator alternation; no adaptive weights or exact repair.</li></ul><p class="small">The relation to Shaw (1998) LNS and Ropke/Pisinger (2006) ALNS is discussed in the research audit. This implementation does not reproduce either method.</p>',
             '举例：两站行程向十站行程搬走一人，原行程缺口从八人变九人，单步反而更差。把两人完整搬完再接受可以越过这个障碍。'),
            ('New baselines and three-seed ablations',
             comparison+f'<p>Mean total objective (EUR) over {len(config["seeds"])} search seeds. All {progress["completed"]} final schedules passed validation.</p><p class="small">Random uses the same supplied feasible seed and decoder. Equal combined counts do not mean equal runtime. Selected cases are exploratory; case 099 seed 0 was used for development.</p>',
             '原版、随机搜索和三个改进配置都从同一可行方案开始；这里只能说明选定案例上的结果。说明均值、波动以及零惩罚数量，不能说全套多种子都完成。'),
            ('Repeat-seed progress at the intended scale',
             refined_chart('convergence.png')+'<p class="small">Mean trajectories and min–max bands across search seeds. Log scale; each arm is aligned by counted operations. Internal insertion checks are reported separately.</p>',
             '看三个随机种子是不是得到同一个惩罚水平，以及改善发生在搜索中还是只有初始方案。阴影只是最小最大范围，不是置信区间。')]
        if 250 in config['cases']:
            additions.append(('Full 250: money and penalties separately',refined_chart('full250_costs.png')+
                '<p class="small">Operational cost and search penalties are separate quantities. A lower score driven by penalties is not the same as cash savings. No global-optimum or GA–PSO claim.</p>',
                '完整二百五十地址单独展示，不能用最大只有二百四十九地址的子集替代。仍有惩罚就明确说还没有达到零惩罚。'))
            additions.extend([
                ('The full dataset, not a smaller proxy',refined_chart('dataset.png')+
                 '<p class="small">All 250 source addresses and original order demands. The study also uses correlated subsets for scale analysis; orders were not independently regenerated.</p>',
                 '说明位置、重量、体积和服务时间分布。选取子集不同于独立生成一百个新城市或新订单。'),
                ('A current feasible vehicle schedule',refined_chart('full250_gantt.png')+
                 '<p class="small">Declared representative: first configured search seed. Regular-pay threshold 480 min; hard return limit 960 min. Rest compliance is not modeled.</p>',
                 '这是本轮新方案，不是以前超过一天的旧路线图。逐辆说明连续多趟、八小时后加班，以及十六小时回库上限。'),
                ('Capacity and remaining short trips',refined_chart('full250_capacity.png')+
                 '<p class="small">Volume percentages use the capacity after the 10% reserve. Minimum 10 stops is soft, maximum 50 is hard. Residual penalties remain a quality problem.</p>',
                 '不要只说总分下降。指出哪些行程仍不足十站，解释这些惩罚代表尚未解决的质量问题。')])
        control_path = refinement/'local_control/summary.csv'
        if control_path.exists():
            with control_path.open(encoding='utf-8',newline='') as stream:
                controls = {int(row['case']):row for row in csv.DictReader(stream)}
            if set(controls) != set(config['cases']):
                raise ValueError('Local-only control is incomplete')
            with (refinement/'summary.csv').open(encoding='utf-8',newline='') as stream:
                individual = list(csv.DictReader(stream))
            control_table = '<table><tr><th>Addresses</th><th>Local only</th><th>Hybrid mean</th><th>Hybrid wins / seeds</th></tr>'
            for case in config['cases']:
                local_total = float(controls[case]['total_eur'])
                hybrid = lookup[case,'ga_relocate_dissolve']
                wins = sum(float(row['total_eur']) < local_total-1e-6 for row in individual
                           if int(row['case'])==case and row['arm']=='ga_relocate_dissolve')
                control_table += f'<tr><td>{250 if case==250 else 150+case}</td><td>{local_total:,.2f}</td><td>{float(hybrid["mean_total_eur"]):,.2f}</td><td>{wins} / {len(config["seeds"])}</td></tr>'
            control_table += '</table>'
            additions.append(('Does genetic search add value here?',control_table+
                '<p class="small">Local-only uses the same initial plan and both neighborhoods, without evolutionary offspring. It is deterministic and may stop early on enumerator exhaustion. Both have the same combined-count ceiling, with different work per count. Equality or a local-only win limits claims about genetic learning.</p>',
                '这是归因检查：把遗传搜索关掉，只保留局部邻域。如果它更好，就不能把改进说成遗传学习的功劳，应该把预算调度列为下一轮问题。'))
        slides[-1] = ('What still needs joint work',
            '<ul><li>Extend the refined configuration beyond these exploratory cases and seeds.</li><li>Freeze common reserve, stop rules and penalties with the PSO team.</li><li>Revalidate matched PSO routes and agree a wall-time comparison.</li><li>Complete paper reading, peer review and rehearsal; explain mechanisms from memory.</li></ul><p class="small">Multiple implementation iterations and repeat-seed baselines are now reviewable. Final grade and broad stability are not established by these experiments.</p>',
            '我们已新增一轮算法改进、三种子验证和基线。全套推广、跨组公平比较、互审与共同理解仍需完成。')
        slides[-1:-1] = additions
    sections = []
    for number, (title, body, note) in enumerate(slides, 1):
        sections.append(f'<section class="slide"><div class="eyebrow">TRANSPORT OPTIMIZATION · {number:02d} / {len(slides):02d}</div><h1>{title}</h1>{body}<aside>{note}</aside><footer>Budapest · Workday benchmark · 2026-11-29</footer></section>')
    css = '''*{box-sizing:border-box}body{margin:0;background:#e2e8f0;color:#172a40;font:22px/1.5 "Segoe UI",Arial,sans-serif}.slide{position:relative;background:#fff;max-width:1280px;min-height:720px;margin:32px auto;padding:44px 64px 65px;border-top:9px solid #0284c7;box-shadow:0 8px 30px #172a4015}h1{font-size:42px;line-height:1.15;letter-spacing:-1px;margin:18px 0 30px}h2{font-size:26px;color:#0369a1}.eyebrow{font-size:14px;letter-spacing:2px;color:#64748b}.lead{font-size:30px;max-width:900px}.metrics{display:flex;gap:24px;margin:28px 0}.metrics>div{flex:1;background:#f0f9ff;padding:18px 25px;border-radius:10px;font-size:18px}.metrics b{display:block;font-size:48px;color:#0369a1}.columns{display:grid;grid-template-columns:1fr 1fr;gap:42px}li{margin:10px 0}a{color:#0369a1}.small{font-size:16px;color:#526478}table{border-collapse:collapse;width:100%;font-size:18px;margin:18px 0}th,td{border-bottom:1px solid #dbe4ee;padding:9px;text-align:left}th{background:#f0f9ff}img{display:block;max-width:100%;max-height:480px;margin:auto}.pipeline{padding:18px;background:#f0f9ff;font-size:22px;border-radius:8px}footer{position:absolute;bottom:22px;font-size:13px;color:#64748b}aside{display:none;font-size:17px;padding:12px;background:#fff7ed;margin:20px 0}.notes aside{display:block}nav{position:fixed;bottom:10px;right:20px;z-index:10;background:#172a40;color:white;padding:8px 16px;border-radius:8px;font-size:13px}@media print{@page{size:landscape;margin:0}body{background:white}.slide{width:100%;height:100vh;min-height:0;margin:0;box-shadow:none;break-after:page;padding:28px 45px;font-size:18px}h1{font-size:34px;margin:12px 0 20px}.metrics{margin:14px 0}.metrics b{font-size:36px}table{font-size:15px}img{max-height:64vh}nav,aside{display:none!important}}'''
    js = '''const slides=[...document.querySelectorAll('.slide')];document.addEventListener('keydown',e=>{if(e.key==='n'){document.body.classList.toggle('notes');return;}if(!['ArrowRight','ArrowLeft','PageDown','PageUp','Home'].includes(e.key))return;e.preventDefault();let i=slides.reduce((best,s,j)=>Math.abs(s.getBoundingClientRect().top)<Math.abs(slides[best].getBoundingClientRect().top)?j:best,0);i=e.key==='Home'?0:Math.max(0,Math.min(slides.length-1,i+(['ArrowRight','PageDown'].includes(e.key)?1:-1)));slides[i].scrollIntoView({behavior:'smooth'});});'''
    document = '<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Budapest delivery scheduling — 100-case results</title><style>'+css+'</style>'+''.join(sections)+'<nav>← → slides · N 中文讲稿 · Ctrl+P export PDF</nav><script>'+js+'</script></html>'
    target = (refinement or results)/'PRESENTATION.html'
    target.write_text(document, encoding='utf-8')
    print(target)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--results', type=Path, default=Path('results/workday_16h_full_paired_seed0'))
    parser.add_argument('--refinement', type=Path, help='Add completed multi-seed refinement slides')
    args = parser.parse_args()
    build(args.results,args.refinement)
