"""What the static checks conclude from what styles do, not from how they are written.

Each table lists samples that must stay quiet and samples that must be reported, as in the reviews they come from.
"""

import json
import unittest
from importlib import import_module
from unittest import mock

from tests import helpers  # noqa: F401  # makes scripts/ importable
import design_eval as de
from dslib.evaluation import project as project_module

regressions = import_module("tests.design-evaluations.test_regressions")

BUTTON = 'const A = () => <button type="button" className="%s">Go</button>;\n'
SLIDE = "@keyframes slide { to { transform: translateX(10px) } }\n"
ICONS = "import { X, Sun, Moon } from 'lucide-react';\n"


class Samples(regressions.Cases):
    def compare(self, rule, name, quiet, loud, wrap="%s"):
        self.check(rule, [(name, wrap.replace("%s", text)) for text in quiet], [(name, wrap.replace("%s", text)) for text in loud])


class FocusStylesThatDrawNothing(Samples):
    def test_utilities(self):
        self.compare("A11Y-002", "a.jsx",
                     ["outline-none focus:ring-2", "outline-none focus:ring-blue-500", "border outline-none focus:ring-0 focus:border-blue-600",
                      "outline-none focus:[box-shadow:0_0_0_3px_blue]", "outline-none focus:inset-ring-2", "outline-none focus:shadow-[0_0_0_3px_blue]",
                      "outline-none focus:bg-blue-50", "outline-none focus:-translate-y-1", "sr-only outline-none focus:not-sr-only"],
                     ["outline-none focus:ring-0", "outline-none focus:ring-transparent", "outline-none focus:shadow-none", "outline-none focus:border-transparent",
                      "outline-none focus:ring-offset-2", "outline-none focus:outline-offset-2", "outline-none focus:outline-0",
                      "outline-none focus:ring-2 focus:ring-transparent", "outline-none focus:text-blue-700", "outline-none focus:font-bold"], BUTTON)

    def test_values_that_change_nothing_by_themselves(self):
        self.compare("A11Y-002", "a.jsx",
                     ["absolute -top-10 outline-none focus:top-0", "-translate-y-full outline-none focus:translate-y-0", "opacity-0 outline-none focus:opacity-100", "scale-95 outline-none focus:scale-100",
                      "outline-none focus:ring-2 focus:ring-blue-500 dark:focus:ring-transparent", "outline-none focus:ring-2 data-[state=open]:focus:ring-transparent",
                      "outline-none focus:border-transparent focus:ring-2"],
                     ["outline-none focus:top-0", "outline-none focus:translate-x-0", "outline-none focus:rotate-0", "outline-none focus:opacity-100", "outline-none focus:fill-none",
                      "outline-none focus:stroke-0", "outline-none focus:scale-100", "-translate-y-full outline-none focus:top-0"], BUTTON)
        self.compare("A11Y-002", "a.scss",
                     [".skip { top: -40px }\n.skip:focus { outline: none; top: 0 }", ".skip { transform: translateY(-100%) }\n.skip:focus { outline: 0; transform: none }",
                      ".bar .skip { opacity: 0 }\n.skip:focus { outline: none; opacity: 1 }", ".skip:not(:focus) { clip-path: inset(50%) }\n.skip:focus { outline: none; clip-path: none }",
                      ".skip { position: absolute; margin-left: -9999px }\n.skip:focus { outline: none; margin-left: 0 }", ".skip { position: absolute; left: -99em }\n.skip:focus { outline: none; position: static }",
                      ".skip { @include hidden }\n.skip:focus { outline: none; clip: auto }", ".btn:focus { outline: none; transform: translateY(-2px) }", ".btn { opacity: .8; &:focus { outline: none; opacity: 1 } }",
                      ".skip { margin: 0 }\n.skip.skip { margin: -9em }\n.skip:focus { outline: none; margin: 0 }"],
                     [".btn:focus { outline: none; %s }" % what for what in ("transform: none", "transform: translate(0, 0)", "filter: none", "opacity: 1", "top: 0", "visibility: visible", "rotate: 0deg",
                                                                              "stroke-width: 0", "clip-path: none", "scale: 1")] +
                     [".btn { top: 0 }\n.btn:focus { outline: none; top: 0 }", ".btn { @include base }\n.btn:focus { outline: none; position: relative; margin: 0 }", ".btn { position: relative }\n.btn:focus { outline: none; position: relative }",
                      ".btn:hover { transform: scale(1.05) }\n.btn:focus { outline: none; transform: none }",
                      ".other { top: -40px }\n.btn:focus { outline: none; top: 0 }", "* { margin: 0 }\n.btn { margin: 0 4px }\n.btn:focus { outline: none; margin: 0 4px }"] +
                     # a variant is placed or sized in another way: that says nothing about the plain one
                     [".btn:focus { outline: none; %s }\n%s" % both for both in (("position: relative", ".btn.btn-floating { position: fixed }"), ("position: relative", ".slides .btn { position: absolute }"),
                                                                                 ("height: 36px", ".btn.btn-lg { height: 48px }"), ("width: 100%", ".btn { width: 100% }\n.inline .btn { width: auto }"),
                                                                                 ("margin: 0", ".bar .btn { margin: 0 4px }"))], "%s\n")

    def test_declarations(self):
        self.compare("A11Y-002", "a.scss",
                     ["box-shadow: var(--ring)", "box-shadow: 0 0 0 var(--w) blue", "box-shadow: 0 0 0 0 transparent, 0 0 0 3px blue", "box-shadow: inset 0 0 4px #00f",
                      "box-shadow: 0 0 0 rem(3) $blue", "border-color: transparent transparent blue", "background: #eee 0 0 no-repeat", "transform: scale(1.05)",
                      "svg { stroke: blue; }", "text-decoration-thickness: 3px"],
                     ["box-shadow: 0 0 0 0 transparent", "box-shadow: 0 0 0 0px blue", "box-shadow: 0 0 0 3px rgba(0,0,0,0)", "border: 1px solid transparent",
                      "background: transparent", "background: rgb(0 0 0 / 0)", "color: blue", "font-weight: 700"], "button:focus { outline: none; %s }\n")
        self.compare("A11Y-002", "a.css",
                     ["outline-style: solid; outline-width: 2px", "outline-style: auto", "outline: thick solid blue", "text-decoration: underline"],
                     ["outline-width: 0", "outline: 2px solid rgba(0,0,0,0)"], "button { outline: none }\nbutton:focus-visible { %s }\n")
        self.compare("A11Y-002", "a.css",  # of two for the same property one counts
                     ["box-shadow: none; box-shadow: 0 0 0 3px blue", "box-shadow: 0 0 0 3px blue !important; box-shadow: none"],
                     ["box-shadow: 0 0 0 3px blue; box-shadow: none", "box-shadow: none !important; box-shadow: 0 0 0 3px blue"], "button { outline: none }\nbutton:focus-visible { %s }\n")
        self.compare("A11Y-002", "b.css", ["focus:ring-2"], ["focus:ring-0"], ".btn { @apply px-2 outline-none %s; }\n")

    def test_the_focus_under_other_names(self):
        ring = "{ outline: 2px solid blue }"
        self.compare("A11Y-002", "a.css",
                     [".btn { outline: none }\n.btn.focus-visible " + ring, ".search { outline: none }\n.box.is-focus-within " + ring, ".js-focus-visible :focus:not(.focus-visible) { outline: 0 }", ".btn { outline: none }\n.btn[data-focus-visible] " + ring,
                      ".btn { outline: none }\n[data-keyboard] .btn:focus " + ring, ".search { outline: none }\n.box:has(:focus-visible) " + ring, ".using-mouse .btn:focus { outline: none }", ":where(a, button):focus { outline: none }\nbutton:focus-visible, a:focus-visible " + ring],
                     # a state on its own names none of the elements it is for
                     [".btn { outline: none }\n[data-active] .copy { opacity: 1 }", ".btn { outline: none }\n:focus .copy " + ring, ".btn { outline: none }\n.other.focus-visible " + ring,
                      ".btn.touch-target:focus { outline: none }", ".using-mouse .btn:focus { outline: none }\n.btn:focus { outline: none }",
                      # the more specific removal wins over the general ring
                      "form .btn:focus { outline: none }\n.btn:focus-visible " + ring], "%s\n")

    def test_names_that_only_sound_like_an_input_mode(self):
        ring = "{ outline: 2px solid blue }"
        self.compare("A11Y-002", "a.css",
                     ["body:not(.user-is-tabbing) .btn:focus { outline: none }", "html:not(.keyboardUser) .btn:focus { outline: none }", "[data-whatinput='mouse'] .btn:focus { outline: none }",
                      "[data-using-keyboard=false] .btn:focus { outline: none }", ".is-touch>.btn:focus { outline: none }", ".btn[data-focus-source=mouse]:focus { outline: none }",
                      ".btn:focus { outline: none }\nhtml:not(.touch) .btn:focus-visible " + ring, ".btn:focus { outline: none }\n[data-intent=keyboard] .btn:focus " + ring,
                      ".btn { outline: none }\n.btn.is-focused { box-shadow: 0 0 0 3px blue }"],
                     [".touch-card .btn:focus { outline: none }", ".cursor-pointer .btn:focus { outline: none }", ".pointer .btn:focus { outline: none }", ".touchable-area .btn:focus { outline: none }",
                      ".no-touch .btn:focus { outline: none }", ".btn:not(.no-focus-ring):focus { outline: none }", ".btn:not([data-focus-hidden]):focus { outline: none }",
                      ".focus-trap-button { outline: none; border: 1px solid #ccc }", ".focus-mode-button { outline: none; background: #25e }", ".btn:not(.tab):focus { outline: none }",
                      ".btn:focus { outline: none }\n.keyboard-shortcuts .btn:focus " + ring], "%s\n")

    def test_states_that_a_library_names(self):
        own = [".ant-input:focus, .ant-input-focused", ".Mui-focused", ".MuiButton-root.Mui-focusVisible", ".form-control--focused", ".select__control--is-focused", ".field.p-focus", ".inputFocused",
               ".btn.cdk-keyboard-focused", ".ant-select-focused:not(.ant-select-disabled) .ant-select-selector", ".select2-container--focus .select2-selection", ".btn:focus .btn-inner"]
        self.compare("A11Y-002", "a.css", own, [".btn.no-focus", ".btn.hide-focus", ".focus-ring-button", "[data-active] .btn"], "%s { outline: 0; border-color: #4096ff; box-shadow: 0 0 0 2px #0591ff }\n")
        self.compare("A11Y-002", "a.css", [], own, "%s { outline: 0; color: blue }\n")  # it says that it has the focus, and shows nothing
        # the class is on what is around the field, and one that a script sets speaks for all the parts of its block
        self.compare("A11Y-002", "a.css", [".field.is-focus-within", ".field__box.is-focus", ".field--focused .field__line", ".field--focused", ".field:focus-within"],
                     [".field:focus .field__line", ".fi--focused .fi__line", ".other.is-focus", ".field--open .field__line"], ".field__input { outline: none }\n%s { border-color: blue }\n")
        self.compare("A11Y-002", "a.css", [".btn--focused", ".btn.Mui-focusVisible", ".btn-focus", ".btn.cdk-keyboard-focused", "body .btn:focus-visible"], [".other--focused", ".btn-focusable", ".btn-no-focus"],
                     ".btn { outline: none }\n%s { box-shadow: 0 0 0 3px blue }\n")
        self.compare("A11Y-002", "a.css", [".cdk-mouse-focused .btn:focus", ".btn.cdk-mouse-focused", ".u-mouse-user .btn:focus", ".btn:focus:not(.cdk-keyboard-focused)"],
                     [".btn-touch .icon:focus", ".btn.cdk-keyboard-focused", ".mouse-pad .btn:focus", ".btn.mouse:focus", ".btn:focus:not(.mouse-focused)"], "%s { outline: none }\n")
        self.compare("A11Y-002", "a.css", [".keyboard-focused .btn:focus"], [".mouse-focused .btn:focus"], ".btn:focus { outline: none }\n%s { box-shadow: 0 0 0 3px blue }\n")

    def test_a_utility_that_undoes_a_stylesheet(self):
        self.check("A11Y-002", [{"a.jsx": BUTTON % utilities, "a.css": style} for utilities, style in (
                       ("skip outline-none focus:top-0", ".skip { position: absolute; top: -4rem }"), ("fade outline-none focus:opacity-100", ".fade { opacity: 0 }"),
                       ("skip outline-none focus:translate-y-0", ".bar .skip { transform: translateY(-100%) }"), ("skip outline-none focus:top-0", ".skip { @apply absolute -top-10 }"))],
                   [{"a.jsx": BUTTON % utilities, "a.css": style} for utilities, style in (
                       ("skip outline-none focus:top-0", ".skip { top: 0 }"), ("skip outline-none focus:top-0", ".other { top: -4rem }"), ("skip outline-none focus:left-0", ".skip { top: -4rem }"),
                       ("skip outline-none focus:top-0", ".menu > * { top: -4rem }"), ("fade outline-none focus:opacity-100", ".fade { opacity: 1 }"), ("fade outline-none focus:opacity-100", ".fade:hover { opacity: .5 }"), ("skip outline-none top-0", ".skip { top: -4rem }"))])

    def test_what_a_focus_rule_speaks_for(self):
        ring = "{ box-shadow: 0 0 0 3px blue }"
        self.compare("A11Y-002", "a.css",
                     [".btn:focus { outline: none }\n.btn:focus-visible:not(:disabled) " + ring, ".btn:focus { outline: none }\n.btn:focus-visible:not(.no-ring) " + ring,
                      ".btn:focus { outline: none }\n.btn:enabled:focus-visible " + ring, ".btn:focus { outline: none }\n*:focus-visible:not(.card) " + ring,
                      ".input:focus { outline: none }\n[data-focus-visible] " + ring, ".menu-item { outline: none }\n[data-highlighted] { background: #00f }",
                      ".menu-item { outline: none }\n.menu [data-highlighted] { background: #00f }", ".option { outline: none }\n[aria-selected=true] { background: #00f }",
                      ".search { outline: none }\n.box:has(.search[data-highlighted]) " + ring],
                     [".btn:focus { outline: none }\n*:focus-visible:not(.btn) " + ring, "button:focus { outline: none }\n*:focus-visible:not(button) " + ring,
                      ".input:focus { outline: none }\n[data-highlighted] { background: #00f }", ".btn { outline: none }\n[aria-selected=true] { background: #00f }",
                      ".table-input { outline: none }\n[data-highlighted] { background: #00f }"], "%s\n")

    def test_a_focus_state_that_a_script_keeps(self):
        field = "<input aria-label='q' className='outline-none' %s />"
        note = field % "onFocus={() => set(true)} onBlur={() => set(false)}"
        self.compare("A11Y-002", "a.tsx",
                     ["<div className={focused ? 'ring-2' : ''}>" + note + "</div>", "<div data-focused={focused || undefined}>" + note + "</div>", field % "onFocus={() => setFocused(true)}",
                      field % "onFocus={() => (isFocused.value = true)}", "<div className='has-[[data-highlighted]]:ring-2'>" + field % "" + "</div>"],
                     [field % "onFocus={() => onOpen(true)}", field % "onFocus={(e) => e.target.select()}", "<div className={focused ? 'ring-2' : ''}>" + field % "" + "</div>",
                      "<div className={open ? 'ring-2' : ''}>" + note + "</div>"], "export const A = () => %s;\n")

    def test_classes_that_cannot_all_be_read(self):
        self.compare("A11Y-002", "a.tsx",
                     ['cn("outline-none", focusRing)', 'clsx("outline-none", { "ring-2": focused })', "`outline-none ${styles.focus}`", 'cn("outline-none", isFocusVisible && "ring-2")'],
                     ['cn("outline-none", className)', 'cn("outline-none", wide && "w-full")', '"outline-none"'], 'export const A = () => <button className={%s}>Go</button>;\n')
        self.check("A11Y-002", [("a.tsx", 'const base = "focus-visible:ring-2";\nexport const A = () => <button className={`outline-none ${base}`}>Go</button>;\n'),
                                ("a.svelte", '<button class="outline-none" class:ring-2={focused}>Go</button>')],
                   [("a.svelte", '<button class="outline-none" class:wide={big}>Go</button>')])

    def test_mixins_of_styled_components(self):
        self.compare("A11Y-002", "a.tsx",
                     ["outline: none;\n  &:focus-visible { ${focusRing} }", "outline: none;\n  &:focus-visible { ${({ theme }) => theme.focusRing}; }", "${focusRing}\n  outline: none;",
                      "outline: none;\n  ${hidden}\n  &:focus-visible { outline: 2px solid blue; }"],
                     ["outline: none;\n  ${spacing}", "${spacing}\n  outline: none;"], "export const B = styled.button`\n  %s\n`;\n")

    def test_a_mixin_on_its_own_line_hides_nothing_that_follows(self):
        self.compare("MOT-005", "a.tsx", ["${text}\n  color: red;"], ["${text}\n  transition: all 0.2s;", "${text};\n  transition: all 0.2s;", "${text} ${more}\n\n  ${third}\n  transition: all 0.2s;"],
                     "const P = styled.p`\n  %s\n`;\n")


class NamesOfComponents(Samples):
    def test_buttons_and_links_that_show_only_an_icon(self):
        self.compare("A11Y-012", "a.tsx",
                     ['<Button size="icon"><X /><span className="sr-only">Close</span></Button>', '<Button size="icon" aria-label="Close"><X /></Button>',
                      '<Button size="icon" {...props}><X /></Button>', '<Button size="icon">{icon}</Button>', '<Tooltip title="Close"><IconButton><X /></IconButton></Tooltip>',
                      "<CloseButton><X /></CloseButton>", "<Item render={<Button><X /></Button>}>Close</Item>", '<Button aria-hidden="true"><X /></Button>',
                      '<Button slot="increment"><X /></Button>', "<ComboBox><Label>Pet</Label><Button><X /></Button></ComboBox>", "<DatePicker><Label>Day</Label><Button><X /></Button></DatePicker>",
                      '<Hint description="Close"><Tooltip description="Close"><Button><X /></Button></Tooltip></Hint>'],
                     ['<Button size="icon"><X className="h-4" /></Button>', '<Button size="icon">{dark ? <Sun /> : <Moon />}</Button>', "<IconButton onClick={close}><X /></IconButton>",
                      '<Button slot="close"><X /></Button>', "<Tooltip><Button><X /></Button></Tooltip>"],
                     ICONS + "export default () => %s;\n")
        self.compare("A11Y-013", "a.tsx",
                     ['<Link href="/x" aria-label="GitHub"><X /></Link>', '<Link href="/x"><X /> GitHub</Link>', '<Link href="/"><Logo /></Link>',
                      '<Link href="/x"><AiCard /></Link>', '<Link href="/x"><MdPreview /></Link>', '<Link href="/x"><Icons /></Link>'],
                     ['<Link href="/x"><X /></Link>', "<Button asChild><Link href='/x'><X /></Link></Button>", '<Link href="/x"><Lucide.Github /></Link>', '<Link href="/x"><GithubIcon /></Link>'],
                     ICONS + "import * as Lucide from 'lucide-react';\nexport default () => %s;\n")

    def test_icons_of_other_packages_and_of_the_project(self):
        for where in ("@remixicon/react", "iconoir-react", "react-icons/fa6", "@phosphor-icons/react", "@fluentui/react-icons", "@primer/octicons-react", "@/components/icons", "./icons/close", "../social-icons",
                      "iconsax-react", "@material-symbols-svg/react", "react-ionicons", "@icon-park/react", "@mui/icons-material", "@acme/icons"):
            self.check("A11Y-012", [("a.tsx", "import { Close } from '%s';\nexport default () => <button type='button'><Close /> Close</button>;\n" % where)],
                       [("a.tsx", "import { Close } from '%s';\nexport default () => <button type='button'><Close /></button>;\n" % where),
                        ("a.tsx", "import * as All from '%s';\nexport default () => <Button><All.Close /></Button>;\n" % where)])
        for where in ("./icon-button", "./lexicons", "@/components/iconography", "./close"):
            self.check("A11Y-012", [("a.tsx", "import { Close } from '%s';\nexport default () => <button type='button'><Close /></button>;\n" % where)], [])
        # an icon by its own name, wherever it comes from
        named = "import { %s } from '%s';\nexport default () => <button type='button'><%s /></button>;\n"
        self.check("A11Y-012", [], [("a.tsx", named % (name, where, name.split()[-1])) for name, where in (
            ("Logout", "@mui/icons-material"), ("MdLogout", "react-icons/md"), ("LogoutOutlined", "@ant-design/icons"), ("Logout", "./icons"), ("Close", "@vicons/ionicons5"),
            ("CreditCard", "@/components/icons"), ("BadgeCheck", "./icons"), ("BrandGithub", "./icons"), ("List", "./icons"), ("Trash", "@/components/ui/icon"), ("Close as Shut", "./icons"), ("Badge", "lucide-react"))])
        # what else is kept with the icons may hold words, a logo above all
        shown = "import %s from '%s';\nexport default () => <button type='button'><%s /></button>;\n"
        self.check("A11Y-012", [("a.tsx", shown % ("{ %s }" % name, where, name)) for name, where in (
                       ("CloseLabel", "./icons"), ("Logo", "./icons"), ("AcmeLogo", "@/components/icons"), ("AcmeLogo", "@acme/icons"), ("Brand", "./icons"), ("UserRow", "./icons"), ("EmptyState", "./empty-icon"),
                       ("BrandLogos", "@acme/icons"), ("StatusBadge", "./icons"), ("UserCard", "./icons"), ("Title", "./title-with-icon"))]
                       + [("a.tsx", shown % ("SiteLogo", "./icons/site-logo", "SiteLogo")), ("a.tsx", shown % ("Title", "./title-with-icon", "Title")), ("a.tsx", named % ("UserCard as Person", "./icons", "Person"))],
                   [("a.tsx", shown % ("{ GithubLogo }", "@phosphor-icons/react", "GithubLogo")), ("a.tsx", shown % ("Close", "./close-icon", "Close")), ("a.tsx", shown % ("Close", "../icon", "Close"))])

    def test_a_component_names_what_is_inside_only_when_it_can(self):
        """A wrapper called FormProvider or EmojiPicker says nothing about the label of a field."""
        self.compare("A11Y-011", "a.tsx",
                     ["<FormField name='email'><input type='email' /></FormField>", "<FormItem><input type='email' /></FormItem>", "<Form.Group controlId='e'><Form.Label>Email</Form.Label><input type='email' /></Form.Group>",
                      "<FormGroup label='Email'><input type='email' /></FormGroup>", "<ComboBox label='Pet'><input /></ComboBox>", "<DatePicker {...props}><input /></DatePicker>",
                      "<Combobox><Label>Pet</Label><input /></Combobox>", "<HStack as='label'><input type='checkbox' /> Remember me</HStack>", "<Labelled text='Email'><input type='email' /></Labelled>"],
                     ["<FormProvider><input type='email' /></FormProvider>", "<FormContainer><input type='email' /></FormContainer>", "<FormModal><textarea /></FormModal>", "<FormGroup><input type='email' /></FormGroup>",
                      "<EmojiPicker><input type='text' /></EmojiPicker>", "<Combobox><input /></Combobox>", "<FormGroup><Label htmlFor='other'>Email</Label><input type='email' /></FormGroup>"],
                     "export default () => <form>%s</form>;\n")
        self.compare("A11Y-012", "a.tsx",
                     ["<Button slot='previous'><X /></Button>", "<Button slot='remove'><X /></Button>", "<Calendar><Label>Day</Label><Button><X /></Button></Calendar>"],
                     ["<Button slot='end'><X /></Button>", "<Button slot='trigger'><X /></Button>", "<EmojiPicker><Button><X /></Button></EmojiPicker>", "<DatePicker><Button><X /></Button></DatePicker>"],
                     ICONS + "export default () => %s;\n")
        calendar = ICONS + "import { Calendar } from '%s';\nexport default () => <Calendar><Button><X /></Button></Calendar>;\n"
        wrapper = "export { Calendar } from 'react-aria-components';\n"
        self.check("A11Y-012", [("a.tsx", calendar % "react-aria-components"), {"a.tsx": calendar % "./calendar", "calendar.tsx": wrapper},
                                {"a.tsx": calendar % "./calendar", "calendar.tsx": "import * as Aria from 'react-aria-components';\n"}],
                   [("a.tsx", calendar % "./calendar")] + [{"a.tsx": calendar % "./calendar", "b.tsx": other} for other in (
                       "// TODO: try react-aria here\n", "import { useFocusRing } from 'react-aria';\n", "import { Button } from 'react-aria-components';\n")])
        self.compare("A11Y-012", "a.tsx", ["SearchField", "NumberField", "ComboBox"], ["Search", "Field"], ICONS + "export default () => <%s aria-label='Pet'><Input /><Button><X /></Button></%s>;\n")
        # whoever says what a button does has to say what it is called
        self.check("A11Y-012", [], [("a.tsx", ICONS + "export default () => <SearchField><IconButton onClick={clear}><X /></IconButton></SearchField>;\n")])

    def test_the_options_of_a_list_that_takes_the_keys_itself(self):
        self.compare("A11Y-004", "a.tsx",
                     ["<ul role='listbox' tabIndex={0} aria-activedescendant={id}><li role='option' onClick={pick}>a</li></ul>", "<div role='menu' tabIndex={-1}><div role='menuitem' onClick={pick}>a</div></div>",
                      "<div aria-activedescendant={id}><div role='option' onClick={pick}>a</div></div>",
                      "<div><input role='combobox' aria-controls='l' aria-activedescendant={id} /><ul id='l' role='listbox'><li role='option' onClick={pick}>a</li></ul></div>",
                      "<ul role='listbox' {...listProps}><li role='option' onClick={pick}>a</li></ul>",
                      "<ul role='menu' onKeyDown={move}><li role='menuitem' tabIndex={-1} onClick={pick}>a</li></ul>",
                      "<div onKeyDown={onKeys}><ul role='menu'><li role='menuitem' tabIndex={-1} onClick={pick}>a</li></ul></div>",
                      "<div onKeyDown={(e) => { if (e.key === 'Escape') close(); if (e.key === 'ArrowDown') next(); }}><ul role='menu'><li role='menuitem' tabIndex={-1} onClick={pick}>a</li></ul></div>",
                      "<ul role='menu' aria-activedescendant={id}><li role='menuitem' onClick={pick}>a</li></ul>"],
                     ["<ul role='listbox'><li role='option' onClick={pick}>a</li></ul>", "<ul role='listbox' tabIndex={0}><li onClick={pick}>a</li></ul>", "<div role='option' tabIndex={0} onClick={pick}>a</div>",
                      # a dialog or a region that takes the focus does nothing for the items in it
                      "<div role='dialog' tabIndex={-1}><ul><li role='menuitem' onClick={pick}>a</li></ul></div>", "<div role='region' tabIndex={0}><div role='option' onClick={pick}>a</div></div>",
                      "<main role='main' tabIndex={-1}><div role='tab' onClick={pick}>a</div></main>", "<div onKeyDown={close}><div role='button' tabIndex={0} onClick={pick}>a</div></div>",
                      # neither does one that closes on Escape, or a field that points at the options of its own list
                      "<div onKeyDown={closeOnEscape}><ul><li role='menuitem' tabIndex={-1} onClick={pick}>a</li></ul></div>",
                      "<div onKeyDown={(e) => { if (e.key === 'Escape') setOpen(false) }}><ul><li role='menuitem' tabIndex={-1} onClick={pick}>a</li></ul></div>",
                      "<div><input role='combobox' aria-activedescendant={id} /><ul role='menu'><li role='menuitem' onClick={pick}>a</li></ul></div>"],
                     "export default () => %s;\n")

    def test_fields_named_only_by_a_placeholder(self):
        self.compare("A11Y-011", "a.tsx",
                     ['<TextField placeholder="Email" label="Email" />', '<Input aria-label="Email" placeholder="a@b.c" />',
                      '<Label htmlFor="e">Email</Label><Input id="e" placeholder="a@b.c" />', '<FormControl><Input placeholder="a@b.c" /></FormControl>',
                      '<Form.Item label="Email"><Input placeholder="a@b.c" /></Form.Item>', '<Input type="email" name="email" />', '<Row label="Email"><input type="email" /></Row>',
                      '<Input placeholder="a@b.c" {...props} />', '<ComboBox><Label>Pet</Label><Input placeholder="Cat" /></ComboBox>', '<FormRow label="Email"><Input placeholder="a@b.c" /></FormRow>',
                      '<Text as="label" htmlFor="e">Email</Text><Input id="e" placeholder="a@b.c" />'],
                     ['<TextField placeholder="Email" />', '<Input name="email" placeholder="a@b.c" />', '<Label>Email</Label><Input placeholder="a@b.c" />',
                      '<Form.Item name="email"><Input placeholder="a@b.c" /></Form.Item>', '<Text as="label">Email</Text><Input id="e" placeholder="a@b.c" />'],
                     "export default () => <form>%s</form>;\n")

    def test_the_tab_order_of_a_control_that_has_a_name(self):
        self.compare("A11Y-015", "a.jsx", ["<input aria-label='a' tabIndex={0} />", "<input aria-label='a' tabIndex={-1} />", "<input aria-label='a' tabIndex={open ? 2 : 0} />", "<Foo tabIndex={2} />"],
                     ["<input aria-label='a' tabIndex={2} />"], "export default () => %s;\n")
        self.check("A11Y-015", [], [("a.html", "<label>x <select tabindex=4><option>a</option></select></label>"), ("a.vue", "<template><input aria-label=a :tabindex=\"3\" /></template>")])


class MotionBehindNames(Samples):
    def test_keyframes_of_styled_components(self):
        self.compare("MOT-001", "a.ts",
                     ["const s = keyframes`from { opacity: 0 }`;\nconst P = styled.div`animation: ${s} 1s;`;",
                      "const s = keyframes`from { left: 9px }`;\nconst P = styled.div`animation: ${s} 1s; @media (prefers-reduced-motion: reduce) { animation: none; }`;",
                      "const P = styled.div`animation: ${unknown} 1s;`;", "const P = styled.div`animation: ${(p) => p.anim} 1s;`;"],
                     ["const s = keyframes`from { left: 9px }`;\nconst P = styled.div`animation: ${s} 1s;`;",
                      "export const s: Keyframes = keyframes`from { left: 9px }`;\nconst x = css`animation: ${s} ${time} ease;`;",
                      "const s = keyframes`from { left: 9px }`;\nconst P = styled.div`animation-name: ${s}; animation-duration: 1s;`;"])

    def test_keyframes_belong_to_their_file(self):
        fade, slide = ("export const s = keyframes`from { %s }`;\n" % what for what in ("opacity: 0", "left: 9px"))
        used = "const P = styled.div`animation: ${s} 1s;`;\n"
        guarded = "const P = styled.div`animation: ${s} 1s; @media (prefers-reduced-motion: reduce) { animation: none; }`;\n"
        for files, expected in (({"a.ts": fade + used, "b.ts": slide + guarded}, []), ({"a.ts": slide + used, "b.ts": fade + used}, ["a.ts"]),
                                ({"a.ts": "import { s } from './b';\n" + used, "b.ts": slide}, ["a.ts"]), ({"a.ts": "import { s } from './b';\n" + used, "b.ts": slide, "c.ts": fade}, [])):
            with self.subTest(files):
                self.assertEqual([f.path for f in self.findings(self.site(files)) if f.code == "MOT-001"], expected)

    def test_named_queries_in_components(self):
        self.compare("MOT-001", "a.ts",
                     ["${media.motionOk} { animation: ${s} 1s; }", "animation: ${s} 1s; ${reducedMotion} { animation: none; }", "animation: ${s} 1s; ${media.reducedMotion`animation: none;`}",
                      "@media ${(p) => p.theme.motionSafe} { animation: ${s} 1s; }", "animation: ${s} 1s; ${media.noMotion} { animation: none; }", "animation: ${s} 1s;\n  ${noMotion}"],
                     ["${media.wide} { animation: ${s} 1s; }", "${Icon} { animation: ${s} 1s; }", "animation: ${s} 1s;\n  ${reducedPadding}"], "const s = keyframes`from { left: 9px }`;\nconst P = styled.div`\n  %s\n`;\n")

    def test_named_queries_and_mixins(self):
        self.compare("MOT-001", "a.css",
                     ["@custom-media --ok (prefers-reduced-motion: no-preference);\n@media (--ok) { .a { animation: slide 1s } }",
                      "@custom-media --ok (prefers-reduced-motion: no-preference);\n@custom-media --fancy (--ok);\n@media (--fancy) { .a { animation: slide 1s } }",
                      "@custom-media --calm (prefers-reduced-motion: reduce);\n@media not (--calm) { .a { animation: slide 1s } }",
                      "@media (--motionOK) { .a { animation: slide 1s } }", ".a { animation: slide 1s }\n@media (--motionNotOK) { .a { animation: none } }",
                      ".a { @variant motion-safe { animation: slide 1s } }", ".a { animation: slide 1s; @variant motion-reduce { animation: none } }",
                      "@custom-variant calm (@media (prefers-reduced-motion: reduce));\n.a { animation: slide 1s; @variant calm { animation: none } }",
                      "@custom-variant calm { @media (prefers-reduced-motion: reduce) { @slot; } }\n.a { animation: slide 1s; @variant calm { animation: none } }"],
                     ["@custom-media --md (width >= 48rem);\n@media (--md) { .a { animation: slide 1s } }", ".a { @variant md { animation: slide 1s } }",
                      "@custom-variant motion-wide (@media (width >= 48rem));\n.a { @variant motion-wide { animation: slide 1s } }"], SLIDE + "%s\n")
        self.compare("MOT-001", "a.less", ["@media @calm { .a { animation: none } }"], ["@media @wide { .a { animation: none } }"],
                     SLIDE + "@calm: ~\"(prefers-reduced-motion: reduce)\";\n@wide: ~\"(min-width: 60em)\";\n.a { animation: slide 1s }\n%s\n")
        ok = "@mixin motion-ok { @media (prefers-reduced-motion: no-preference) { @content; } }\n"
        self.compare("MOT-001", "a.scss",
                     [ok + ".a { @include motion-ok { animation: slide 1s; } }", ok + ".a { @include m.motion-ok() { animation: slide 1s; } }",
                      "@mixin calm { @media (prefers-reduced-motion: reduce) { @content; } }\n.a { animation: slide 1s; @include calm { animation: none; } }",
                      "@mixin calm { @media (prefers-reduced-motion: reduce) { @content; } }\n.a { animation: slide 1s; @include tools.calm { animation: none; } }",
                      ".a { animation: slide 1s; @include reduced-motion { animation: none; } }", ".a { animation: slide 1s; @include respond(reduced-motion) { animation: none; } }",
                      "$calm: '(prefers-reduced-motion: reduce)';\n.a { animation: slide 1s; @media #{$calm} { animation: none; } }",
                      ".a { animation: slide 1s; @media #{$reduced-motion} { animation: none; } }",
                      # one of the same name that wraps nothing says nothing about the other
                      "@mixin calm { @media (prefers-reduced-motion: reduce) { @content; } }\n@mixin calm { color: red; }\n.a { animation: slide 1s; @include calm { animation: none; } }"],
                     ["@mixin wide { @media (min-width: 60em) { @content; } }\n.a { @include wide { animation: slide 1s; } }", ".a { @include tablet { animation: slide 1s; } }",
                      "@mixin motion-wide { @media (min-width: 60em) { @content; } }\n.a { @include motion-wide { animation: slide 1s; } }",
                      "@mixin motion-hover { &:hover { @content; } }\n.a { @include motion-hover { animation: slide 1s; } }", ".a { @include respond(tablet) { animation: slide 1s; } }",
                      "$wide: '(min-width: 60em)';\n.a { @media #{$wide} { animation: slide 1s; } }"], SLIDE + "%s\n")

    def test_mixins_that_only_sound_like_it(self):
        self.compare("MOT-001", "a.scss",
                     ["@include %s;" % name for name in ("reduced-motion", "respect-motion-preference", "no-motion", "motion-safe", "a11y-motion", "disable-animations", "noAnimation")],
                     ["@include %s;" % name for name in ("safe-area-animation", "animation(slide-off .3s ease)", "animation-fill(no-repeat)", "animate-ok-button", "emotion-ok", "motion",
                                                       "seamless-animation", "endless-animation", "book-animation", "motion-offset")],
                     SLIDE + ".a { %s animation: slide 1s }\n")

    def test_a_page_that_a_script_marks_as_still(self):
        off = " { animation: none !important; transition: none !important; scroll-behavior: auto !important }"
        self.compare("MOT-001", "a.css",
                     ["html[data-motion='reduced'] *" + off, ".reduce-motion *" + off, ".no-animations .a" + off, "[data-reduce-motion] .a" + off, "html.reduced-motion .a { animation: none }",
                      "#root[data-motion=off] *" + off, ".app.reduce-motion .a" + off, "html:not(.motion-ok) .a" + off, ".a[data-reduced-motion=true]" + off,
                      "html.js.no-animations .a" + off, "body .no-animations .a" + off, "body .reduce-motion *" + off, ":global(html.no-motion) .a" + off, ":global(.no-animations) *" + off,
                      ":host-context(.no-animations) .a" + off, "html.prefersreducedmotion .a" + off],
                     ["html[data-motion='full'] *" + off, ".promotion *" + off, ".still .a" + off, ".reduce-motion .b" + off, ".reduce-motion .a { color: red }",
                      ".piano-animation *" + off, "html:not(.loaded) .a" + off, ".toast--no-animation .a" + off, ".reduce-motion-toggle .a" + off, "html.dark.no-motion .a" + off,
                      ".card .no-animations .a" + off], SLIDE + ".a { animation: slide 1s infinite }\n%s\n")
        self.compare("MOT-007", "a.css", ["html[data-motion=off]" + off, "[data-motion=off]" + off, ":root.reduce-motion" + off], ["html[data-page=home]" + off, ".a.reduce-motion" + off],
                     "html { scroll-behavior: smooth }\n%s\n")
        # the mark adds to the weight of its rule, so the order does not matter; and a page can be marked for what moves
        self.compare("MOT-001", "a.css", [".reduce-motion .a { animation: none }\n.a { animation: slide 1s }", "html:not(.reduce-motion) .a { animation: slide 1s }", ".motion-ok .a { animation: slide 1s }"],
                     [".still .a { animation: none }\n.a { animation: slide 1s }", "html:not(.loaded) .a { animation: slide 1s }"], SLIDE + "%s\n")

    def test_a_class_that_switches_motion_off_for_one_element(self):
        off = " { animation: none !important; transition: none !important }"
        self.compare("MOT-001", "a.css", ["*" + off + "\n"], ["* { animation: none }\n"], "@media (prefers-reduced-motion: reduce) { %s }\n" + SLIDE + ".a { animation: slide 1s infinite }\n")
        self.compare("MOT-001", "a.css", ["reduce"], ["no-preference"], "@media (prefers-reduced-motion: %s) { .a { animation: none !important } }\n" + SLIDE + ".a { animation: slide 1s infinite }\n")
        self.compare("MOT-001", "a.css", [], [selector + off for selector in (".no-animation", ".animate-none", ".no-motion", ".without-animation", ".a.no-animation", ".a[data-animation='false']",
                                                                              ".card.no-animation .a", ".b .no-animation")],
                     SLIDE + ".a { animation: slide 1s infinite }\n%s\n")

    def test_a_rule_for_what_is_in_the_page_is_for_everything(self):
        moving, still = SLIDE + ".a { animation: slide 1s }\n", "@media (prefers-reduced-motion: reduce) { %s { animation: none } }\n"
        quiet, loud = (("body .a", "html .a", ":root .a", "html body .a"), (".page .a", "body > .a"))
        self.check("MOT-001", *([{"a.css": moving, "b.css": still % one} for one in group] for group in (quiet, loud)))
        self.compare("MOT-007", "a.css", [":root", "html", "*"], ["body", "main"], "html { scroll-behavior: smooth }\n@media (prefers-reduced-motion: reduce) { %s { scroll-behavior: auto !important } }\n")

    def test_a_name_without_a_duration_does_not_bring_the_motion_back(self):
        self.compare("MOT-001", "a.css", ["animation-name: slide", "animation-name: slide }\n.side .a.b.c { animation-duration: 2s",
                                          "animation-name: slide }\n@media (prefers-reduced-motion: no-preference) { .a.b { animation-duration: 1s }"], ["animation: slide 1s", "animation-name: slide; animation-duration: 1s", "animation-name: slide }\n.a.b[data-open] { animation-duration: 1s"],
                     SLIDE + ".a.b.c { %s }\n@media (prefers-reduced-motion: reduce) { .a { animation: none } }\n")

    def test_a_hook_that_hands_the_scroll_position_on_moves_nothing(self):
        self.compare("MOT-001", "a.ts", ["export const useIt = (ref) => { return useScroll({ container: ref }) };\n"], ["const { scrollYProgress } = useScroll();\n"], "import { useScroll } from 'motion/react';\n%s")


class SpaceForImages(Samples):
    def test_sizes_from_elsewhere(self):
        self.compare("PERF-001", "a.jsx",
                     ["const LOGO = { width: '15px', height: '15px' };\nexport const A = () => <p><img src={a} alt='' style={LOGO} /></p>;", "export const A = ({ style }) => <p><img src={a} alt='' style={style} /></p>;",
                      "export const A = () => <p><img src={a} alt='' style={{ ...base }} /></p>;", "export const A = () => <p style={{ height: h }}><img src={a} alt='' /></p>;",
                      "export const A = () => <p><img src={a} alt='' style={{ width: w, height: h }} /></p>;", "export const A = () => <p><img src={a} alt='' sx={{ height: 40 }} /></p>;",
                      "const all = urls.map((u) => <img src={u} alt='' />);\nexport const A = () => <p className='[&_img]:h-full'>{all}</p>;"],
                     ["const LOGO = { opacity: 0.5 };\nexport const A = () => <p><img src={a} alt='' style={LOGO} /></p>;", "export const A = () => <p><img src={a} alt='' style={{ opacity: o }} /></p>;",
                      "export const A = () => <img src={a} alt='' />;", "const all = urls.map((u) => <img src={u} alt='' />);\nexport const A = () => <p className='h-full'>{all}</p>;"], "%s\n")
        self.check("PERF-001", [("a.vue", "<template><img :src='a' alt='' class='photo'></template>\n<style scoped>.card .photo { height: 200px }</style>\n")],
                   [("a.vue", "<template><img :src='a' alt='' class='photo'></template>\n<style scoped>.card .photo { width: 200px }</style>\n")])
        # what is around the image in a whole page is there to see, however little of it is written
        self.compare("PERF-001", "a.html", ["img"], [".card img"], "<!doctype html><title>t</title><style>%s { height: 9px }</style><img src=a alt=''>")
        loose = "export const A = () => <img src={a} alt='' />;\n"
        for css, expected in ((".card img { width: 100%; height: 100% }", False), (".card img { width: 100% }", True), (".card .logo { height: 40px }", True)):
            with self.subTest(css):
                self.assertEqual("PERF-001" in self.codes(self.site({"a.jsx": loose, "a.css": css}, name="loose%d" % len(css))), expected)


    def test_a_style_object_that_may_have_changed_by_then(self):
        shown = "return <p><img src={a} alt='' style={box} /></p>; }"
        self.compare("PERF-001", "a.jsx",
                     ["export function A({ h }) { const box = { borderRadius: 8 }; box.height = h; " + shown, "export function A({ h }) { const box = {}; box['height'] = h; " + shown,
                      "export function A({ size }) { let box = { opacity: 1 }; box = Object.assign(box, size); " + shown, "export function A({ size }) { const box = { opacity: 1 }; Object.assign(box, size); " + shown,
                      "export function A({ big }) { let box = { opacity: 1 }; if (big) box = bigBox; " + shown, "const box = { opacity: 1 };\nexport function A({ box, a }) { " + shown,
                      "const box = { opacity: 1 };\nexport const A = (box) => { " + shown, "const box = { opacity: 1 };\nexport function A(props) { const { box = {} } = props; " + shown],
                     ["export function A({ h }) { const box = { borderRadius: 8 }; other.height = h; " + shown, "const box = { opacity: 1 };\nexport function A({ a }) { if (box == a) return; " + shown,
                      "const box = { opacity: 1 };\nexport function A({ boxes }) { " + shown, "const box: CSSProperties = { opacity: 1 };\nexport function A() { const h = box.height; " + shown])


class SizesOfRealControls(Samples):
    def test_small_buttons(self):
        small, button = ".x { width: 16px; height: 16px } ", '</style><button class="x" type="button">x</button>'
        self.compare("RESP-005", "index.html",
                     [".b { min-width: 44px; min-height: 44px } " + small + '</style><button class="b x" type="button">x</button>',
                      ".b { padding: 12px } " + small + '</style><button class="b x" type="button">x</button>',
                      small + ".top .x { width: 44px; height: 44px }</style><div class=top><button class=x type=button>x</button></div>",
                      small + "@media (pointer: coarse) { .x { width: 44px; height: 44px } }" + button, small + '</style><button type="button"><span class="x"></span> Close</button>',
                      ".x { position: relative; width: 16px; height: 16px } .x::after { content: ''; position: absolute; inset: -14px }" + button,
                      small + '</style><a class="x" href="/">x</a>', ".x { width: 44px !important } " + small + button,
                      ".top .x { width: 44px; height: 44px } " + small + "</style><div class=top><button class=x type=button>x</button></div>",
                      small + "@media (max-width: 40em) { .x { padding: 14px } }" + button,
                      ".x { display: inline-flex; width: 20px; height: 20px }</style><p>See the <a class=x href=/>map</a> for more</p>"],
                     [small + button, ".x { width: 44px; height: 44px } .bar .x { width: 16px; height: 16px }</style><p class=bar><button class=x type=button>x</button></p>",
                      ".x { display: inline-flex; width: 20px; height: 20px }</style><a class=x href=/>x</a>", small + "</style><details><summary class=x>x</summary>a</details>",
                      small + "@media (max-width: 40em) { .x { color: red } }" + button, small + "@media (max-width: 40em) { .x { height: 20px } }" + button,
                      small + "@media (min-width: 60em) { .x { width: 44px; height: 44px } }" + button],
                     "<style>%s")
        self.compare("RESP-005", "a.css", [".btn-close { position: relative; width: 16px; height: 16px }\n.btn-close::before { content: ''; position: absolute; inset: -14px }"],
                     [".btn-close { width: 16px; height: 16px }", ".btn-close { width: 16px; height: 16px }\n.tip::before { content: ''; position: absolute; inset: -14px }"])
        self.compare("RESP-005", "a.jsx", ["relative h-4 w-4 before:absolute before:-inset-3", "h-4 w-4 p-3", "h-4 w-4 max-md:h-11 max-md:w-11", "h-4 w-4 pointer-coarse:size-11", "sr-only h-4 w-4",
                                           "size-4 max-sm:h-[var(--row)]", "size-4 max-sm:size-full"],
                     ["h-4 w-4", "h-4 w-4 max-md:opacity-50", "h-4 w-4 md:h-11", "size-5 max-sm:size-4", "h-4 w-4 max-md:p-0", "h-4 w-4 p-0", "size-4 max-sm:w-[20px]"], BUTTON)
        # hidden from view until it gets the focus
        self.compare("RESP-005", "index.html", ["1px"], ["2px", "16px"], "<style>.x { width: %s; height: %s; overflow: hidden } .x:focus-visible { width: auto; height: auto }</style><button class=x type=button>x</button>")
        self.check("RESP-005", [("a.jsx", "const A = () => <button type='button' className='relative h-4 w-4'><span className='absolute -inset-2.5' />x</button>;\n")],
                   [("a.vue", "<template><button v-for='i in 3' class=dot type=button>x</button></template>\n<style scoped>.dot { width: 8px; height: 8px }</style>\n")])

    def test_a_rule_is_reported_once_however_many_controls_it_makes_small(self):
        found = self.findings(self.site({"a.html": "<style>.x { width: 16px; height: 16px }</style>" + "<button class=x type=button>x</button>\n" * 3}))
        self.assertEqual([f.line for f in found if f.code == "RESP-005"], [1])

    def test_fixed_widths_in_markup(self):
        self.compare("RESP-006", "a.jsx",
                     ["<div className='w-[900px] max-w-full'>x</div>", "<div className='md:w-[900px]'>x</div>", "<div className='w-[900px] max-md:w-full'>x</div>",
                      "<div className='absolute w-[900px] blur-3xl'>x</div>", "<div className='overflow-x-auto'><p className='w-[900px]'>x</p></div>", "<div className='w-[320px]'>x</div>",
                      "<img alt='' src='a' className='w-[900px] h-auto' />", "<div style={{ width: 900, maxWidth: '100%' }}>x</div>", "new ImageResponse(<div style={{ width: 1200 }}>x</div>)",
                      "<div className='hidden w-[900px] lg:block'>x</div>", "<div className='hidden lg:block'><p className='w-[900px]'>x</p></div>",
                      *("<%s><div><p className='w-[900px]'>x</p></div></%s>" % (name, name) for name in (
                          "ScrollArea", "PerfectScrollbar", "Scrollbars", "Scrollbar", "ScrollViewer", "ScrollSyncPane", "ScrollMenu", "HorizontalScroll", "ScrollTable", "ScrollInner", "SimpleBar", "Scroll.Root")),
                      "<CarouselContent><div className='w-[900px]'>x</div></CarouselContent>",
                      "<HorizontalScroll><p className='w-[900px]'>x</p></HorizontalScroll>", "<ScrollView.Content><p className='w-[900px]'>x</p></ScrollView.Content>"],
                     ["<div className='w-[900px]'>x</div>", "<div className='min-w-[60rem]'>x</div>", "<div style={{ width: 900 }}>x</div>", "<iframe title='m' src='a' className='w-[900px]' />",
                      "<div><ScrollArea /><p className='w-[900px]'>x</p></div>", "<Card><p className='w-[900px]'>x</p></Card>", "<ScrollReveal><p className='w-[900px]'>x</p></ScrollReveal>",
                      "<TableOfContents><p className='w-[900px]'>x</p></TableOfContents>", "<ScrollProgress><p className='w-[900px]'>x</p></ScrollProgress>"]
                     + ["<%s><p className='w-[900px]'>x</p></%s>" % (name, name) for name in ("FadeOnScroll", "SmoothScroll", "ScrollToTop", "ScrollAnimation", "ScrollFadeIn", "ScrollLinkedText")],
                     "export default () => %s;\n")
        image = '<img alt="" src=a style="width: 900px">'
        self.check("RESP-006", [("a.html", "<style>img { max-width: 100% }</style>" + image)], [("a.html", image), ("a.css", "img.hero { width: 900px }")])


class LinksAndFonts(Samples):
    def test_placeholder_links(self):
        self.compare("TECH-003", "a.jsx",
                     ['<a href="#">Back to top</a>', '<a href="#">Top</a>', '<a href="#" aria-label="Scroll to top">x</a>', '<a href="#pricing">Pricing</a>',
                      '<b data-a={"#"}>x</b>', '<svg><use href="#" /></svg>', '[{ name: "Docs", href: "#" + id }]', "[{ url: '#' + h.id, title: 'x' }]", '<A href={ok ? item.url : "#"}>x</A>',
                      '<a href="#" role="button" data-bs-toggle="dropdown">More</a>'],
                     ['<a href="#">Pricing</a>', '<a href="#">Top stories</a>', '<Link href="#">Pricing</Link>', '[{ name: "Docs", href: "#" }].map((n) => <a href={n.href}>{n.name}</a>)',
                      '[{ href: "#", name: "Docs" }]'],
                     "export default () => <div>{%s}</div>;\n")
        self.check("TECH-003", [("a.ts", 'type Item = { name: string; href: "#" | string };\n')], [("a.ts", 'export const nav = [\n  { name: "Docs",\n    href: "#" },\n];\n')])

    def test_icon_fonts_need_no_swap(self):
        self.compare("PERF-008", "a.html", ["css2?family=Material+Symbols+Outlined:opsz@24", "icon?family=Material+Icons|Material+Icons+Outlined", "css2?family=Lora&display=swap"],
                     ["css2?family=Lora", "css2?family=Lora&family=Material+Icons"], '<link rel=stylesheet href="https://fonts.googleapis.com/%s">')


class TextForScreenReaders(Samples):
    def test_it_is_not_judged_for_contrast_whatever_its_class_is_called(self):
        page = "<!doctype html><title>t</title><style>body { background: #fff } p { color: #ccc } .vh { %s }</style><p class=vh>For screen readers</p>"
        for name, wrap in (("a.html", page), ("a.css", ".vh { color: #ccc; background: #fff; %s }\n")):
            self.compare("A11Y-016", name, ["width: 1px; height: 1px; overflow: hidden", "clip-path: inset(50%)", "position: absolute; clip: rect(0 0 0 0)",
                                            "position: absolute; left: -9999px", "position: fixed; top: -999em", "text-indent: -9999px"],
                         ["position: absolute; overflow: hidden", "width: 1px; height: 1px", "clip: rect(0 0 0 0)", "left: -9999px", "position: absolute; left: -20px", "clip-path: inset(50% 0 0 0)"], wrap)

    def test_content_set_by_alpine_and_angular_names_a_control(self):
        self.compare("A11Y-012", "a.html", ["<button x-html='label'></button>", "<button ng-bind-html='label'></button>"], ["<button x-show='open'></button>"])


class DarkPages(Samples):
    def test_a_dark_page_or_theme_has_to_tell_the_browser(self):
        page = "<!doctype html><html lang=en><head><title>t</title>%s</head><body><p>x</p></body></html>"
        dark = "body { background: #fff } @media (prefers-color-scheme: dark) { body { background: #111 } }"
        self.compare("TECH-005", "index.html",
                     ["<style>body { background: #fff }</style>", "<style>:root { color-scheme: light dark } " + dark + "</style>",
                      "<meta name=color-scheme content='light dark'><style>" + dark + "</style>", "<style>" + dark + "</style><script>document.documentElement.style.colorScheme = 'dark'</script>",
                      "<link rel=stylesheet href=theme.css><style>" + dark + "</style>", "<style>@media (prefers-color-scheme: dark) { img { opacity: 0.8 } }</style>",
                      "<style>.btn.dark { background: #111 }</style>", "<style>pre.dark { background: #111 }</style>", "<style>.card[data-variant='dark'] { background: #111 }</style>"],
                     ["<style>" + dark + "</style>", "<style>:root { --bg: #111 } body { background: var(--bg) }</style>", "<style>:root { --bg: #fff } .dark { --bg: #111 }</style>",
                      "<style>[data-theme='dark'] { --bg: #111 }</style>", "<style>html.theme-dark { --bg: #111 }</style>", "<style>.dark .card { background: #111 }</style>",
                      "<style>body.dark-mode { background: #111 }</style>", "<style>:where(.dark, .dark *) { --bg: #111 }</style>", "<style>:global(.dark) .card { background: #111 }</style>",
                      "<style>:host-context(.dark) { background: #111 }</style>"], page)
        # a switch for the theme is no dark part of the page
        self.compare("TECH-005", "index.html", [], ["<style>[data-theme='dark'] { --bg: #111 }</style>"], page.replace("<p>x</p>", "<button data-theme=dark>Dark</button>"))
        self.compare("TECH-005", "index.html", ["<style>.dark { background: #111; color: #fff }</style>"], [], page.replace("<p>x</p>", "<a class=dark href=x>Buy</a>"))  # a class on a link is how it looks
        self.compare("TECH-005", "index.html", ["<style>:host(.dark) { background: #111 }</style>"], [], page)
        section = page.replace("<p>x</p>", "<footer class=dark>x</footer>")
        self.compare("TECH-005", "index.html", ["<style>.dark { --bg: #111 }</style>"], ["<style>:root.dark { --bg: #111 }</style>", "<style>html.dark { --bg: #111 }</style>"], section)
        self.compare("TECH-005", "index.html", ["<style>[data-theme='dark'] { --bg: #111 }</style>"], ["<style>html[data-theme='dark'] { --bg: #111 }</style>"],
                     page.replace("<p>x</p>", "<footer data-theme=dark>x</footer>"))
        self.check("TECH-005", [("a.html", "<!doctype html><title>t</title><body class='bg-white dark:bg-black'>x")], [("a.html", "<!doctype html><title>t</title><body class='bg-neutral-950 text-white'>x")])


class WhatAScanCovers(regressions.Base):
    def test_a_route_is_not_taken_for_build_output(self):
        page = "export default () => <img src='a.png' />;\n"
        root = self.site({"app/vendor/page.tsx": page, "src/pages/build/index.vue": "<template><img src=a></template>", "routes/out/x.svelte": "<img src=a>",
                          "src/features/build/Card.tsx": page, "src/vendor/lib/a.jsx": page,
                          "app/dist/server/app/chunk.js": page, "vendor/lib/a.jsx": page, "dist/a.jsx": page, "node_modules/x/a.jsx": page})
        project = de.load_project(root)
        self.assertEqual([s.rel for s in project.sources], ["app/vendor/page.tsx", "routes/out/x.svelte", "src/features/build/Card.tsx", "src/pages/build/index.vue"])
        self.assertEqual(project.skipped_folders, ["dist", "vendor", "app/dist", "src/vendor"])
        code, out, _ = self.cli(str(root))
        self.assertIn("not read, as build output or third-party code: dist, vendor, app/dist, src/vendor;", out)
        self.assertEqual(json.loads(self.cli(str(root), "--json")[1])["skipped_folders"], ["dist", "vendor", "app/dist", "src/vendor"])
        self.assertEqual([s.rel for s in de.load_project(root / "dist").sources], ["a.jsx"])  # named: read

    def test_what_lies_above_a_project_says_nothing_about_it(self):
        """~/src/shop: that somebody keeps their projects in a folder called src makes no source of the build output."""
        page = "export default () => <img src='a.png' />;\n"
        home = self.site({"src/shop/index.html": "<h1>t</h1>", "src/shop/dist/App.jsx": page, "src/shop/src/build/App.jsx": page}, name="home")
        shop = home / "src" / "shop"

        def skipped(folder):
            with mock.patch("dslib.paths.user_home", return_value=home.resolve()):
                return json.loads(self.cli(str(folder), "--json")[1])["skipped_folders"]
        self.assertEqual(skipped(shop), ["dist"])
        self.assertEqual(skipped(shop / "src"), [])  # it may be the src of a project that nothing marks
        (shop / ".git").mkdir()
        self.assertEqual(skipped(shop), ["dist"])
        self.assertEqual(skipped(shop / "src"), [])  # a part of the src of a repository, whichever folder is named

    def test_a_folder_that_is_asked_for_is_read_whatever_is_excluded(self):
        root = self.site({"legacy/a.css": "a{}", "legacy/old/b.css": "a{}"})

        def read(*exclude, target="legacy"):
            return [s.rel for s in de.load_project(root / target, exclude, root).sources]
        for glob in ("legacy", "legacy/", "legacy/**", "legacy/*", "./legacy"):
            self.assertEqual((read(glob), read(glob, target=".")), (["a.css", "old/b.css"], []), glob)
        self.assertEqual((read("legacy/old"), read("old"), read("legacy/*.css"), read("**"), read("*.css")), (["a.css"], ["a.css"], ["old/b.css"], [], []))
        self.assertEqual([s.rel for s in de.load_project(root / "legacy", ["legacy"]).sources], ["a.css", "old/b.css"])  # the same without a repository

    def test_an_incomplete_scan_is_not_a_pass(self):
        root = self.site({"f%d.css" % i: "a{}" for i in range(5)})
        with mock.patch.object(project_module, "MAX_FILES", 3):
            for argv in ((), ("--strict",), ("--fail-on", "never")):
                self.assertEqual(self.cli(str(root), *argv)[0], 3, argv)
            (root / "bad.html").write_text("<img src=a>", encoding="utf-8")
            self.assertEqual(self.cli(str(root))[0], 1)  # an error found counts for more
        self.assertEqual(self.cli(str(root), "--exclude", "bad.html", "--strict")[0], 0)  # what is left out on purpose is not missing


if __name__ == "__main__":
    unittest.main()
