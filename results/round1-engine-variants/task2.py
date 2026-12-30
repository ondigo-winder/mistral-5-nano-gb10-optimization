# Perf workload B: the phase-2 pipeline at 262K (21 short answers + 4 long reports).
set_opt(**ALL)
prebuild(small,'mixed262K')
evaluate(small,262144,briefs,paths)
