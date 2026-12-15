# SPDX-License-Identifier: GPL-2.0+
# Copyright 2026 Simon Glass <sjg@chromium.org>

"""Tests for the U-Boot additions to kconfiglib

U-Boot's Kconfig lets an option be defined once for several phases, with a
'phases' line. The C tool in U-Boot (scripts/kconfig) creates a symbol for each
phase and kconfiglib has to do the same, so that the board scan and qconfig
see the same options and values.
"""

import os
import tempfile
import unittest

from buildman import kconfiglib

# Phases used by most of the tests
PHASES = '''# Phases used by the test
tpl	bootph-pre-sram
spl	bootph-pre-ram
ppl	-		primary
'''

# These are from U-Boot's scripts/kconfig/tests/phases: the Kconfig file, the
# configuration to start from and the CONFIG lines which the C tool writes
PHASES_KCONFIG = '''config SPL
	bool "Enable SPL"

config TPL
	bool "Enable TPL"

config ARCH_X
	bool "Architecture X"

config DM
	bool "Driver model"
	phases all

config PRINTF
	bool "printf()"
	phases ppl spl

config SERIAL
	bool "Serial"
	phases all
	depends on DM
	select PRINTF

config SERIAL
	phases !ppl
	depends on PPL_SERIAL
	default y

config MAX_SIZE
	hex "Maximum size"
	phases spl tpl
	default 0x1000

config GLOBAL
	bool "Same in every phase, except for a twin"

config SPL_GLOBAL
	bool "Twin written out by hand"

config USES_GLOBAL
	bool "Depends on an option with no phases"
	phases all
	depends on GLOBAL

config PRIMARY_ONLY
	bool "Only in the primary phase"
	phases ppl
	default y

menu "Menu"
	depends on DM

config IN_MENU
	bool "In a menu"
	phases all

endmenu

menu "Partitions"

config PART_DOS
	bool "DOS partition table"

config PARTITIONS
	def_bool y
	phases all

endmenu

if SERIAL

config IN_IF
	bool "In an if block"
	phases all
	default y

endif

config BY_ARCH
	bool "Default set by the architecture"
	phases all

if ARCH_X

config BY_ARCH
	phases all
	default y

endif
'''

PHASES_CONFIG = '''CONFIG_SPL=y
CONFIG_TPL=y
CONFIG_ARCH_X=y
CONFIG_DM=y
CONFIG_SPL_DM=y
CONFIG_SERIAL=y
CONFIG_SPL_MAX_SIZE=0x2000
CONFIG_GLOBAL=y
CONFIG_USES_GLOBAL=y
CONFIG_SPL_USES_GLOBAL=y
CONFIG_TPL_USES_GLOBAL=y
CONFIG_SPL_IN_MENU=y
CONFIG_TPL_IN_MENU=y
'''

PHASES_EXPECTED = '''CONFIG_SPL=y
CONFIG_TPL=y
CONFIG_ARCH_X=y
CONFIG_DM=y
CONFIG_PRINTF=y
CONFIG_SERIAL=y
CONFIG_GLOBAL=y
# CONFIG_SPL_GLOBAL is not set
CONFIG_USES_GLOBAL=y
CONFIG_PRIMARY_ONLY=y
# CONFIG_IN_MENU is not set
# CONFIG_PART_DOS is not set
CONFIG_PARTITIONS=y
CONFIG_IN_IF=y
CONFIG_BY_ARCH=y
# CONFIG_TPL_DM is not set
CONFIG_TPL_MAX_SIZE=0x1000
CONFIG_TPL_PARTITIONS=y
CONFIG_TPL_BY_ARCH=y
CONFIG_SPL_DM=y
CONFIG_SPL_PRINTF=y
CONFIG_SPL_SERIAL=y
CONFIG_SPL_MAX_SIZE=0x2000
CONFIG_SPL_IN_MENU=y
CONFIG_SPL_PARTITIONS=y
CONFIG_SPL_IN_IF=y
CONFIG_SPL_BY_ARCH=y
'''

# These are from U-Boot's scripts/kconfig/tests/phases_choice, in the same way
CHOICE_KCONFIG = '''config SPL
	bool "Enable SPL"

config TPL
	bool "Enable TPL"

config DM
	bool "Driver model"
	phases all

choice
	prompt "Console"
	phases all
	depends on DM
	default CONSOLE_UART

config CONSOLE_UART
	bool "UART"

config CONSOLE_NONE
	bool "None"

endchoice

config UART_RATE
	int "UART rate"
	phases all
	depends on CONSOLE_UART
	default 115200

choice
	prompt "Loader"
	phases spl tpl
	default LOADER_MMC

config LOADER_MMC
	bool "MMC"

config LOADER_SPI
	bool "SPI"

config LOADER_NAND
	bool "NAND"
	phases spl

endchoice
'''

CHOICE_CONFIG = '''CONFIG_SPL=y
CONFIG_TPL=y
CONFIG_DM=y
CONFIG_SPL_DM=y
CONFIG_SPL_CONSOLE_NONE=y
CONFIG_TPL_LOADER_SPI=y
'''

CHOICE_EXPECTED = '''CONFIG_SPL=y
CONFIG_TPL=y
CONFIG_DM=y
CONFIG_CONSOLE_UART=y
# CONFIG_CONSOLE_NONE is not set
CONFIG_UART_RATE=115200
# CONFIG_TPL_DM is not set
# CONFIG_TPL_LOADER_MMC is not set
CONFIG_TPL_LOADER_SPI=y
CONFIG_SPL_DM=y
# CONFIG_SPL_CONSOLE_UART is not set
CONFIG_SPL_CONSOLE_NONE=y
CONFIG_SPL_LOADER_MMC=y
# CONFIG_SPL_LOADER_SPI is not set
# CONFIG_SPL_LOADER_NAND is not set
'''

# These are from U-Boot's scripts/kconfig/tests/phases_tools, in the same way
TOOLS_PHASES = '''# Phases used by the test
spl	bootph-pre-ram
ppl	-		primary
'''

TOOLS_KCONFIG = '''config SPL
	bool "Enable SPL"

config DM
	bool "Driver model"
	phases all

config FIT
	bool "FIT images"
	phases ppl spl

config FIT
	def_bool y
	phases tools

config FIT_SIGNATURE
	bool "FIT signatures"
	phases ppl spl
	depends on FIT

config FIT_SIGNATURE
	def_bool y
	phases tools
	depends on FIT && TOOLS_LIBCRYPTO

config FIT_MAX_SIZE
	hex
	phases ppl tools
	depends on FIT_SIGNATURE
	default 0x1000

config TOOLS_LIBCRYPTO
	bool "Use libcrypto in the host tools"
	default y

config USES_DM
	def_bool y
	phases tools
	depends on DM
'''

TOOLS_CONFIG = '''CONFIG_SPL=y
CONFIG_DM=y
CONFIG_SPL_DM=y
CONFIG_FIT=y
CONFIG_SPL_FIT=y
'''

TOOLS_EXPECTED = '''CONFIG_SPL=y
CONFIG_DM=y
CONFIG_FIT=y
# CONFIG_FIT_SIGNATURE is not set
CONFIG_TOOLS_LIBCRYPTO=y
CONFIG_SPL_DM=y
CONFIG_SPL_FIT=y
# CONFIG_SPL_FIT_SIGNATURE is not set
CONFIG_TOOLS_FIT=y
CONFIG_TOOLS_FIT_SIGNATURE=y
CONFIG_TOOLS_FIT_MAX_SIZE=0x1000
'''

# Start of each test Kconfig, which enables the phases
HEAD = '''config SPL
	bool "Enable SPL"

config TPL
	bool "Enable TPL"

'''


def config_lines(text):
    """Get the lines of a .config file which set or clear an option

    Args:
        text (str): Contents of the file

    Returns:
        list of str: Lines such as 'CONFIG_FOO=y' or '# CONFIG_FOO is not set'
    """
    return [line for line in text.splitlines()
            if line.startswith(('CONFIG_', '# CONFIG_'))]


class TestPhases(unittest.TestCase):
    """Tests for options which are defined once for several phases"""

    def setUp(self):
        # pylint: disable-next=consider-using-with
        self._tmpdir = tempfile.TemporaryDirectory()
        self.srctree = self._tmpdir.name
        self._old_srctree = os.environ.get('srctree')
        os.environ['srctree'] = self.srctree

    def tearDown(self):
        if self._old_srctree is None:
            del os.environ['srctree']
        else:
            os.environ['srctree'] = self._old_srctree
        self._tmpdir.cleanup()

    def write(self, fname, data):
        """Write a file into the source tree

        Args:
            fname (str): Filename relative to the tree
            data (str): Contents to write
        """
        path = os.path.join(self.srctree, fname)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, 'w', encoding='utf-8') as outf:
            outf.write(data)

    def parse(self, kconfig, phases=PHASES):
        """Parse a Kconfig file

        Args:
            kconfig (str): Contents of the Kconfig file
            phases (str): Contents of scripts/xpl_phases, None to leave it out

        Returns:
            kconfiglib.Kconfig: Parsed Kconfig
        """
        self.write('Kconfig', kconfig)
        if phases is not None:
            self.write('scripts/xpl_phases', phases)
        return kconfiglib.Kconfig(warn=True, warn_to_stderr=False)

    def check_error(self, kconfig, expect, phases=PHASES):
        """Check that a Kconfig file is rejected

        Args:
            kconfig (str): Contents of the Kconfig file
            expect (str): Text which the error message must contain
            phases (str): Contents of scripts/xpl_phases, None to leave it out
        """
        with self.assertRaises(kconfiglib.KconfigError) as exc:
            self.parse(kconfig, phases)
        self.assertIn(expect, str(exc.exception))

    def write_config(self, kconf):
        """Write the configuration and get the lines which matter

        Args:
            kconf (kconfiglib.Kconfig): Kconfig to write

        Returns:
            list of str: Lines which set or clear an option
        """
        fname = os.path.join(self.srctree, 'out.config')
        kconf.write_config(fname)
        with open(fname, encoding='utf-8') as inf:
            return config_lines(inf.read())

    def test_config(self):
        """The configuration matches what the C tool writes"""
        kconf = self.parse(PHASES_KCONFIG)
        self.assertEqual([], kconf.warnings)
        self.write('config', PHASES_CONFIG)
        kconf.load_config(os.path.join(self.srctree, 'config'))
        self.assertEqual(config_lines(PHASES_EXPECTED),
                         self.write_config(kconf))

    def test_symbols(self):
        """A symbol is created for each phase, with its own dependencies"""
        kconf = self.parse(HEAD + '''config DM
	bool "Driver model"
	phases all

config SERIAL
	bool "Serial"
	phases ppl spl
	depends on DM

config MAX_SIZE
	hex "Maximum size"
	phases !ppl
	default 0x1000
''')
        syms = kconf.syms
        self.assertEqual(kconfiglib.BOOL, syms['SPL_SERIAL'].orig_type)
        self.assertNotIn('TPL_SERIAL', syms)
        self.assertEqual('DM', kconfiglib.expr_str(syms['SERIAL'].direct_dep))
        self.assertEqual('SPL_DM && SPL',
                         kconfiglib.expr_str(syms['SPL_SERIAL'].direct_dep))

        # An option which leaves out the primary phase has no symbol there
        self.assertEqual(kconfiglib.UNKNOWN, syms['MAX_SIZE'].orig_type)
        self.assertEqual([], syms['MAX_SIZE'].nodes)
        self.assertEqual(kconfiglib.HEX, syms['TPL_MAX_SIZE'].orig_type)

        # The options of each phase are in a menu of their own
        prompts = [node.prompt[0] for node in kconf.menus]
        self.assertEqual(['TPL phase options', 'SPL phase options'], prompts)

    def test_combine(self):
        """Entries are combined, keeping the 'if' around a later one"""
        kconf = self.parse(HEAD + '''config ARCH_X
	bool "Architecture X"

if ARCH_X

config FOO
	phases all
	default y

endif

config FOO
	bool "Foo"
	phases all
''')
        for name, cond in (('FOO', 'ARCH_X'), ('SPL_FOO', 'ARCH_X && SPL')):
            sym = kconf.syms[name]
            self.assertEqual(1, len(sym.nodes))
            self.assertEqual('Foo', sym.nodes[0].prompt[0])
            self.assertEqual(
                [('y', cond)],
                [(kconfiglib.expr_str(val), kconfiglib.expr_str(expr))
                 for val, expr in sym.defaults])

        # The option is not limited to that architecture
        self.assertEqual('y', kconfiglib.expr_str(kconf.syms['FOO'].direct_dep))

    def test_twin(self):
        """An option with a twin for another phase only is off in this one"""
        kconf = self.parse(HEAD + '''config GLOBAL
	bool "Same in every phase, except for a twin"

config SPL_GLOBAL
	bool "Twin written out by hand"

config USES
	bool "Depends on an option with no phases"
	phases all
	depends on GLOBAL
''')
        deps = {name: kconfiglib.expr_str(kconf.syms[name].direct_dep)
                for name in ('USES', 'SPL_USES', 'TPL_USES')}
        self.assertEqual({'USES': 'GLOBAL', 'SPL_USES': 'SPL_GLOBAL && SPL',
                          'TPL_USES': 'n'}, deps)

    def test_primary_only(self):
        """A list of phases with only the primary phase works"""
        kconf = self.parse('''config FOO
	bool "In every phase"
	phases all

config BAR
	bool "Only in the primary phase"
	phases ppl
''', 'ppl - primary\n')
        self.assertEqual(['# CONFIG_FOO is not set', '# CONFIG_BAR is not set'],
                         self.write_config(kconf))
        self.assertEqual([], kconf.menus)

    def test_flags(self):
        """Other flags in the list of phases are ignored"""
        kconf = self.parse('''config FOO
	bool "In every phase"
	phases all
''', 'rpl - resident\nspl bootph-pre-ram # runs before primary\n'
                       'ppl - primary\n')
        self.assertIn('RPL_FOO', kconf.syms)
        self.assertIn('SPL_FOO', kconf.syms)
        self.assertNotIn('PPL_FOO', kconf.syms)

    def test_no_phases(self):
        """The list of phases is not needed if nothing uses 'phases'"""
        kconf = self.parse('''config FOO
	bool "Foo"
	default y
''', None)
        self.assertEqual(['CONFIG_FOO=y'], self.write_config(kconf))

    def test_select_warning(self):
        """Selecting an option with a single symbol gives a warning"""
        kconf = self.parse(HEAD + '''config PLAIN
	bool "Same in every phase"

config ALSO_PLAIN
	bool "Also the same in every phase"

config HAS_TWIN
	bool "Has a twin written out by hand"

config SPL_HAS_TWIN
	bool "Twin for SPL"

config NET
	bool "Networking"
	phases all
	select PLAIN
	imply PLAIN
	select PPL_ALSO_PLAIN
	select HAS_TWIN

config PRIMARY_NET
	bool "Networking in the primary phase"
	phases ppl
	select PLAIN
''')
        msg = ("Kconfig:19: warning: 'NET' {} 'PLAIN', which is the same in "
               "every phase: use 'PPL_PLAIN' if this is intended")
        self.assertEqual([msg.format('selects'), msg.format('implies')],
                         kconf.warnings)

    def test_choice(self):
        """A choice with phases has a choice of its own in each phase"""
        kconf = self.parse(CHOICE_KCONFIG)
        self.assertEqual([], kconf.warnings)
        self.write('config', CHOICE_CONFIG)
        kconf.load_config(os.path.join(self.srctree, 'config'))
        self.assertEqual(config_lines(CHOICE_EXPECTED),
                         self.write_config(kconf))

        # Each phase's options are in a choice of their own
        syms = kconf.syms
        console = syms['CONSOLE_UART'].choice
        spl_console = syms['SPL_CONSOLE_UART'].choice
        self.assertIsNot(console, spl_console)
        self.assertEqual([syms['SPL_CONSOLE_UART'], syms['SPL_CONSOLE_NONE']],
                         spl_console.syms)
        self.assertIs(syms['SPL_CONSOLE_NONE'], spl_console.selection)
        self.assertEqual('SPL_DM && SPL',
                         kconfiglib.expr_str(spl_console.direct_dep))
        self.assertEqual(
            [('SPL_CONSOLE_UART', 'SPL_DM && SPL')],
            [(kconfiglib.expr_str(val), kconfiglib.expr_str(expr))
             for val, expr in spl_console.defaults])

        # An option can have only some of the choice's phases
        self.assertNotIn('TPL_LOADER_NAND', syms)
        self.assertIs(syms['SPL_LOADER_MMC'].choice,
                      syms['SPL_LOADER_NAND'].choice)

        # A choice which leaves out the primary phase has no choice there
        self.assertEqual([], syms['LOADER_MMC'].nodes)
        self.assertIsNone(syms['LOADER_MMC'].choice)

        # Console has one choice for each phase and Loader one for SPL and TPL
        self.assertEqual(5, len(kconf.unique_choices))

    def test_choice_primary(self):
        """An option in a choice without phases can have the primary phase"""
        kconf = self.parse(HEAD + '''choice
	prompt "Board"
	default BOARD_A

config BOARD_A
	bool "Board A"
	phases ppl

config BOARD_B
	bool "Board B"

endchoice

config BOARD_NAME
	string "Board name"
	phases ppl spl
	default "a" if BOARD_A
	default "other"
''')
        self.assertEqual([], kconf.warnings)
        syms = kconf.syms

        # The option stays in the choice, which is not copied for any phase
        self.assertIs(syms['BOARD_A'].choice, syms['BOARD_B'].choice)
        self.assertEqual(1, len(kconf.unique_choices))
        self.assertNotIn('SPL_BOARD_A', syms)

        # It is off in SPL, so SPL's board name does not use it
        syms['SPL'].set_value(2)
        self.assertEqual(['CONFIG_SPL=y', '# CONFIG_TPL is not set',
                          'CONFIG_BOARD_A=y', '# CONFIG_BOARD_B is not set',
                          'CONFIG_BOARD_NAME="a"',
                          'CONFIG_SPL_BOARD_NAME="other"'],
                         self.write_config(kconf))

        # Any other phase is an error
        self.check_error(HEAD + '''choice
	prompt "Board"

config BOARD_A
	bool "Board A"
	phases ppl spl

endchoice
''', "Kconfig:10: error: 'BOARD_A' is in a choice without phases, so can "
                         "only have the primary phase")

    def test_tools(self):
        """'tools' creates the symbol for the host tools"""
        kconf = self.parse(TOOLS_KCONFIG, TOOLS_PHASES)
        self.assertEqual([], kconf.warnings)
        self.write('config', TOOLS_CONFIG)
        kconf.load_config(os.path.join(self.srctree, 'config'))
        self.assertEqual(config_lines(TOOLS_EXPECTED),
                         self.write_config(kconf))

        # The host tools have their own attributes
        syms = kconf.syms
        self.assertEqual('TOOLS_FIT && TOOLS_LIBCRYPTO', kconfiglib.expr_str(
            syms['TOOLS_FIT_SIGNATURE'].direct_dep))
        self.assertEqual('SPL_FIT && SPL', kconfiglib.expr_str(
            syms['SPL_FIT_SIGNATURE'].direct_dep))

        # 'all' does not include the host tools
        self.assertNotIn('TOOLS_DM', syms)
        self.assertEqual('n', syms['TOOLS_USES_DM'].str_value)

        # None of the options for the host tools has a prompt, so neither
        # does their menu
        self.assertEqual(['SPL phase options'],
                         [node.prompt[0] for node in kconf.menus
                          if node.prompt[0].endswith('phase options')])

    def test_empty_menu(self):
        """A copy of a menu has no prompt if none of its options has one"""
        kconf = self.parse(PHASES_KCONFIG)
        syms = kconf.syms
        self.assertEqual('Partitions',
                         syms['PARTITIONS'].nodes[0].parent.prompt[0])
        for name in ('SPL_PARTITIONS', 'TPL_PARTITIONS'):
            parent = syms[name].nodes[0].parent
            self.assertEqual(name[:3] + ' phase options', parent.prompt[0])
        self.assertEqual(1, len([node for node in kconf.menus
                                 if node.prompt[0] == 'Partitions']))

    def test_errors(self):
        """Uses of 'phases' which are not supported are reported"""
        self.check_error(HEAD + '''config SERIAL
	bool "Serial"
	phases all

config SERIAL
	default y
''', "Kconfig:11: error: 'SERIAL' has phases, so each of its entries needs "
                         "a 'phases' line")
        self.check_error(HEAD + '''choice
	prompt "Console"

config CONSOLE_UART
	bool "UART"
	phases all

endchoice
''', "Kconfig:10: error: 'CONSOLE_UART' is in a choice without phases, so "
                         "can only have the primary phase")
        self.check_error(HEAD + '''choice
	prompt "Bus"
	phases spl

config BUS_A
	bool "A"
	phases ppl spl

endchoice
''', "Kconfig:11: error: 'BUS_A' is in a choice, so cannot have phases which "
                         "the choice does not")
        self.check_error(HEAD + '''config DM
	bool "Driver model"
	phases all

config SPL_DM
	bool "Driver model in SPL"
''', "Kconfig:11: error: 'SPL_DM' comes from the phases of 'DM', so cannot "
                         "have an entry")
        self.check_error(HEAD + '''config CRC
	def_bool y
	phases tools

config TOOLS_CRC
	bool "CRC in the host tools"
''', "Kconfig:11: error: 'TOOLS_CRC' comes from the phases of 'CRC', so "
                         "cannot have an entry")
        self.check_error(HEAD + '''config FOO
	bool "Foo"
	phases rpl
''', "unknown phase 'rpl'")
        self.check_error(HEAD + '''config FOO
	bool "Foo"
	phases spl !spl
''', "'phases' leaves the option with no phases")
        self.check_error(HEAD + '''menu "Menu"
	phases all
endmenu
''', "'phases' is only supported in a config or choice entry")

    def test_value_errors(self):
        """The value of an option which is not in the phase cannot be used"""
        head = HEAD + '''config SIZE
	int "Size"
	phases ppl
	default 8

'''
        msg = ("error: 'SIZE' is not in the TPL phase, so its value cannot be "
               "used")
        self.check_error(head + '''config RANGED
	int "Has a range"
	phases all
	range 1 SIZE
''', msg)
        self.check_error(head + '''config USES_SIZE
	int "Default from another option"
	phases all
	default SIZE
''', msg)
        self.check_error(head + '''config COMPARES
	bool "Compares another option"
	phases all
	depends on SIZE > 4
''', msg)

    def test_table_errors(self):
        """A missing list of phases, or one with no primary phase, is rejected"""
        kconfig = '''config FOO
	bool "Foo"
	phases all
'''
        self.check_error(kconfig, 'cannot be read', None)
        self.check_error(kconfig, 'has no primary phase',
                         'spl bootph-pre-ram\n')

    def test_uboot(self):
        """The tests in a U-Boot tree give the same result, if there is one"""
        uboot = os.environ.get('UBOOT_SRC')
        tdir = uboot and os.path.join(uboot, 'scripts/kconfig/tests/phases')
        if not tdir or not os.path.exists(tdir):
            self.skipTest('No U-Boot tree with a test for phases')
        for name in ('phases', 'phases_choice', 'phases_choice_primary',
                     'phases_tools'):
            tdir = os.path.join(uboot, 'scripts/kconfig/tests', name)
            if not os.path.exists(tdir):
                continue
            with self.subTest(name):
                os.environ['srctree'] = tdir
                kconf = kconfiglib.Kconfig(warn=True, warn_to_stderr=False)
                self.assertEqual([], kconf.warnings)
                kconf.load_config(os.path.join(tdir, 'config'))
                with open(os.path.join(tdir, 'expected_config'),
                          encoding='utf-8') as inf:
                    self.assertEqual(config_lines(inf.read()),
                                     self.write_config(kconf))
