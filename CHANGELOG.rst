Changelog
=========

All notable changes to this project are documented here. The format is
based on `Keep a Changelog <https://keepachangelog.com/en/1.1.0/>`_ and
the project follows `Semantic Versioning <https://semver.org/>`_.

0.8.0 - 2026-12-15
------------------

Changed
~~~~~~~
- An option in a choice without a ``phases`` line can have ``phases ppl``,
  as U-Boot's Kconfig now allows. It stays in the choice but is left out of
  the xPL phases. Any other phases are still an error.

Removed
~~~~~~~
- qconfig's ``-u`` option, which rewrote U-Boot's ``scripts/conf_nospl``
  with ``--scan-source``. U-Boot uses ``phases ppl`` instead of that file.

0.7.0 - 2026-12-08
------------------

Added
~~~~~
- A ``phases`` line can list ``tools``, as U-Boot's Kconfig now allows,
  creating the ``TOOLS_`` version of the option for the host tools. ``all``
  does not include it.

Changed
~~~~~~~
- The copy of a menu in a phase's options has no prompt if none of the
  options in it has one, as in U-Boot's Kconfig, rather than appearing as an
  empty menu.

0.6.0 - 2026-12-05
------------------

Added
~~~~~
- A ``choice`` can have a ``phases`` line, as U-Boot's Kconfig now allows.
  Each phase listed has a choice of its own, holding that phase's version of
  each option in it, so the board scan and qconfig see the same options as
  U-Boot's own tools.

Changed
~~~~~~~
- Sizes, configs and kept outputs cover every xPL phase listed in
  ``scripts/xpl_phases`` in the tree being built, not just SPL and TPL, so
  VPL is reported now, as is any new phase such as MON. A tree without the
  file uses TPL, VPL and SPL.

0.5.0 - 2026-11-24
------------------

Added
~~~~~
- ``--filter-blob-warnings`` filters out the messages which binman produces
  about missing binary blobs. These are expected when building without the
  blobs, and with a lot of boards they run to thousands of lines.

Changed
~~~~~~~
- When the output is not a terminal, e.g. in a CI log, a line of progress is
  shown at most once a minute and when the build finishes, instead of one for
  each build. The line cannot be overwritten there, so each update took up two
  lines of the log.
- A board is counted as having warnings only if some of its output is left
  after filtering. The filters therefore apply to the counts in the progress
  line and to the return code, as well as to what is shown.

Fixed
~~~~~
- With ``-Y``, a board whose output is all filtered out is no longer shown as
  having warnings.
- ``-Y`` filters out the migration warnings which U-Boot produces now. It
  only matched the older form, which has a line of ``=`` above and below.
- ``-y`` also filters out the ``also defined at`` lines which follow a
  devicetree warning.
- The documentation says that ``-y`` and ``-Y`` work when building, as well
  as with ``-s``, rather than suggesting that they are only for ``-s``.
- The lto-wrapper warning about serial compilation is no longer reported. It
  appears when a board is built with one job, which is Buildman's choice.

0.4.0 - 2026-11-21
------------------

Added
~~~~~
- kconfiglib understands the ``phases`` attribute of U-Boot's Kconfig, which
  defines an option once for several phases. As the C tool does, it reads the
  phases from ``scripts/xpl_phases`` in the source tree and creates a symbol
  for each phase of an option, so that the board scan and qconfig work with a
  tree which uses it. A tree without ``phases`` lines is handled as before.

0.3.1 - 2026-11-18
------------------

Fixed
~~~~~
- The board scan stops with an error if a scanner process fails, or a
  board is missing from the result, instead of carrying on without the
  boards which that process was scanning.
- The board scan uses at most 32 processes. With about 250 or more, as on
  a machine with that many CPUs, the last ones ran out of file
  descriptors which ``select()`` can handle and failed, so that some
  boards were left out.

0.3.0 - 2026-11-18
------------------

Added
~~~~~
- ``--shard K/N`` builds one of N shards of the selected boards: the boards
  are sorted by target name and every Nth one is kept, starting with the Kth.
  This allows a large build to be split evenly across several CI jobs.

Fixed
~~~~~
- 32-bit and 64-bit LoongArch boards are told apart by
  ``CONFIG_ARCH_LA64``, so each is built with the right toolchain, as for
  RISC-V and ARM.

0.2.0 - 2026-10-23
------------------

Changed
~~~~~~~
- Commits which cannot affect a board are skipped by default, as
  ``--skip-unaffected`` did. Use ``--no-skip-unaffected`` to build every
  commit.
- The U-Boot Python library is now a dependency, from the ``u-boot-pylib``
  package, rather than a copy vendored into buildman. A distributed build
  sends it to the workers along with buildman.

Fixed
~~~~~
- With adjusted configs (``-a`` or ``-r``), a board is reconfigured only when
  needed, as without them, rather than for every commit, and applying the
  adjustments runs make once fewer.
- ``buildman --coverage`` runs the tests even when the path to buildman
  contains 'binman', 'patman' or 'pickman', instead of passing them the wrong
  argument and reporting low coverage.
- A distributed build (``--dist``) records the same sizes as a local one:
  U-Boot proper, SPL and TPL, each with its ``.rodata`` size and named
  relative to the build directory, so that ``-S`` compares them correctly
  across commits built on different machines.

0.1.0 - 2026-10-05
------------------

Changed
~~~~~~~
- Buildman is now developed in its own repository at
  https://github.com/deinde-dev/buildman, with its history carried over from
  the U-Boot tree.
- Buildman is distributed as the self-contained ``buildman`` package, with
  ``u_boot_pylib``, the patman modules it uses and U-Boot's ``qconfig`` tool
  vendored in, installable from PyPI with ``pip install buildman``. It no
  longer depends on the ``u_boot_pylib`` and ``patch-manager`` packages.
- For distributed builds, the boss copies just the buildman package to each
  worker, since this now includes everything the worker needs.
- Documentation is now published at https://buildman.readthedocs.io/.

Earlier releases
----------------

Releases 0.0.7 and earlier were published from the U-Boot tree and predate
this changelog.
