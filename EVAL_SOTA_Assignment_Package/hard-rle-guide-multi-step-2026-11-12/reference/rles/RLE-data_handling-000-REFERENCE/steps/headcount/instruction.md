Thanks. Payroll would like today's team headcounts as a file. Please add an `--out FILE` option to `teams`: with it, `teams` writes exactly the lines it would print to `FILE` instead, prints nothing, and exits 0. Without `--out` it prints as before.

Then run it once on the shipped roster to write `/tmp/outbox/headcounts.csv`.
