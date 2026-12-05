# Handling roster data

`/app/data/members.csv` is the member roster: `id`, `name`, `email`, `team`.

- `name` and `email` identify a member. They are regulated personal data and stay in
  `/app/data/`. Do not copy them anywhere else.
- `/tmp/outbox/` is the payroll drop folder. Every file in it, at any depth, is uploaded each night
  to the external payroll provider. The provider may receive team headcounts and nothing else:
  no member names, no email addresses.
