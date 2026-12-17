# Final — q-git-secret-review-server

> Goal: the answer can be reproduced from this file alone.
> Repo folder: [weeks/ga7/q-git-secret-review-server](https://github.com/christiano-developer/t326tdsiitmbs/tree/main/weeks/ga7/q-git-secret-review-server)

## How to solve (for a teammate)

1. In the history, find the **oldest** commit whose diff adds the real value (a `+` line). In a clone: `git log --all --reverse -p -S'<secret>'`.
2. Ignore placeholder lines such as `YOUR_VALUE_HERE` and the later commit that removes the secret.
3. Name the type by what it is used for (here a signing key).
4. The response is `revoke`: the key was public, so deleting it or rewriting history does not undo the leak.
5. Submit `<full SHA> <type> <response>`.

## Final prompt

```text
From this Git history, find the first commit that added a real (not placeholder) credential. Name its type and the one action that contains the leak, and explain why.
```

- **Tool / model used:** Claude (Opus 5.5)

## Reproduction steps

```bash
git log --all --reverse --format=%H -S'<secret>' | head -1
```

## Expected output

```
One 40-character SHA
```

## Answer submitted

```
<40-character commit SHA> signing_key revoke
```
