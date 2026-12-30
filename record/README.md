# Record

`dieroll_157.json` is an excerpt of the data set of a die-roll study on honesty: 157 participants and 15 selected variables.
The data set will be available on validagent.org. This excerpt is a prototype for the demonstrators and not a separate
source: please use and cite the data set on validagent.org. Licence: CC BY-NC 4.0.

The file has three parts. `dataset` describes the data set, `variables` defines each variable (label, type, options,
question) and its use, and `persons` holds the values. The use says what a variable is for: `agent` (describes the
person), `situation` (part of the task), `comparison` (only for comparison with the results of the agents) or
`documentation`. A missing value is `null`; answers outside the scale are listed as `nonsubstantive`.

The adapters in `adapters/` turn the record into the input of EDSL, SOTOPIA and Concordia. Each writes this input and
a transfer report, which shows for every variable whether and in which form it was passed on.
