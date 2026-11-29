# Contributing samples

Samples are copied into real projects, so each one must stay small, runnable and tested.

## Where a sample goes

```text
<module>/<language>-<framework>/
```

- `<module>`: the Qaechi module the sample is about: `parser`, later `parser-batch`, `security`.
  A sample that combines modules goes in `recipes/<name>/`.
- `<language>-<framework>`: `python-fastapi`, `node-express`, `typescript-node`,
  `java-spring-boot`, `go-nethttp`, `csharp-aspnet`, ...

## What every sample has

1. **README.md** with three sections in this order:
   1. *Declare the dependency* (the exact lines for that build tool)
   2. *Use it* (the smallest working call)
   3. *Run this sample*
2. **A test** that checks the result against `shared/expected/` and runs **without API keys**.
3. **No secrets.** Read `QAECHI_INTERNAL_TOKEN`, `QAECHI_PARSER_URL` and model keys from the
   environment; never commit `.env`.
4. **Pinned versions** of Qaechi modules, matching `versions.env`.
5. **A CI entry** in `.github/workflows/samples.yml`.

## Adding a Qaechi module (qaechi-parser-batch, qaechi-security, ...)

1. Add its version to `versions.env` (`QAECHI_<MODULE>_VERSION`, `QAECHI_<MODULE>_REF`).
2. Add its service to `compose/docker-compose.yml` under a profile with the module name.
3. Create `<module>/` with at least one Python and one HTTP-client sample.
4. Add expected results to `shared/expected/` and a CI job.
5. List the samples in the README table.

## Pull requests

Titles follow [Conventional Commits](https://www.conventionalcommits.org/): `feat: add go sample`,
`fix: ...`, `docs: ...`, `chore: ...`.
