# Restructure the commits

For finished work whose commits mix concerns. The result is one commit per concern, as in a
slice plan, with the same final tree.

1. Note the old tip: `git rev-parse HEAD`. Find the base: `git merge-base HEAD <target>`.
2. `git reset --soft <base>`, then `git reset` to unstage.
3. Show the slice plan, then commit one concern per commit, with `git add -p` or by file.
4. `git diff <old-tip> HEAD` prints nothing. When it prints something, stop and show the user.
5. The branch stays local until the user asks for a push. A pushed branch needs
   `--force-with-lease`: ask first.

Done when the diff in step 4 is empty and each commit holds one concern.
