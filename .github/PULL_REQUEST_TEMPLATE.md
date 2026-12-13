## Summary

<!-- What changes, and why? Link related issues with "Fixes #123". -->

## Type of change

- [ ] Bug fix
- [ ] New feature
- [ ] Parser or client adapter
- [ ] Retrieval, packing, or memory behavior
- [ ] Documentation
- [ ] Benchmark
- [ ] Maintenance

## Verification

<!-- Commands you ran and their result. Use a minimal synthetic repository where possible. -->

```text
python -m unittest discover -s tests -v
```

## Checklist

- [ ] The change is focused and described above.
- [ ] Tests pass on Python 3.9 and a current Python.
- [ ] New behavior has a regression test.
- [ ] No secrets, `.mneme/` databases, or `*.mneme-bak-*` backups are included.
- [ ] Documentation is updated, including the Chinese READMEs when user-facing behavior changes.
- [ ] The context pack budget invariant still holds (`tokens <= budget`).
- [ ] Security implications are stated, or this change has none.
- [ ] Every commit has a `Signed-off-by:` line (`git commit -s`).
