# Playbook of {{name}}

How every task is done. The auditor proposes changes with `kingdom.py propose`; the owner decides, and every change is measured before and after.

1. **Read** the whole brief, your role file (with its lessons) and only the documents it asks for.
2. **Look** at the real state before touching anything (`git status`, tests, the file you will change).
3. **Do** the smallest change that meets the brief, inside your routes.
4. **Test**: run the test that proves it. If there is none, write it.
5. **Document**: if you touched code, touch its topic's document in the same commit.
6. **Commit** only your routes: `git add path1 path2` and `git commit -m "..." -- path1 path2`.
7. **Report** in 10 lines max: what you did, how it was checked and what is pending.

## What worked
Tricks that passed review (added by the kingdom itself when a guard says `VERDICT: OK: <trick>`; max 10).
