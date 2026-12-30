exec(compile(Path('/input/task_p2_common.py').read_text(),'/input/task_p2_common.py','exec'),globals())
set_opt(**ALL)
prebuild(large,'mixed1M')
evaluate(large,1000000,briefs,paths)
