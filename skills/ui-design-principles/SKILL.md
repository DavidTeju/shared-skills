---
name: ui-design-principles
description: Use when designing, mocking up, critiquing or revising any user interface — app screens, web pages, dashboards, design-canvas artboards, component options, or a round of UI feedback. Applies alongside frontend-design and artifact-design. Covers information density, hierarchy, type scale, reading order, controls, mockup realism, and how to run design rounds.
---

# UI Design Principles

Apply these while designing, and check every screen against them before showing it.

## Content

1. **Concise is not dense.** Every element earns its place on that screen for the decision the user is making there. Cutting beats shrinking text or adding labels. A screen that tries to say everything says nothing well.
2. **Design for the actual audience.** Don't explain what the user already knows. Copy that helps a stranger is noise to the person who built or uses the product daily.
3. **Elements explain themselves, unless they are conventions.** If the user has to ask what a tab, badge or section means, it is usually wrong. A convention they will learn once and use constantly is the exception.

## Hierarchy

4. **Summarise first, expand on demand.** Repeated or detailed items collapse into one summary line that opens (twenty tool calls become "Ran 3 commands, read 2 files"). An element's prominence matches how much it matters right now; background state stays quiet.
5. **Few type sizes, clear jumps.** Use about four or five sizes, each step at least ~1.25× the one below (for example 13 / 16 / 20 / 28 / 40), and two or three weights. Two elements 1–2px apart are either the same level and should match, or different levels and need a visible jump. Count the distinct sizes on a screen; more than five means collapse them.
6. **Reading order follows importance.** The headline comes first and largest; the eye then moves down in the order the information is used. Supporting detail sits under what it supports, never above it. Nothing is said twice on one screen.

## Controls

7. **Mutually exclusive options are one control.** If only one can be active, use a single picker, not a row of side-by-side choices.
8. **A decision sits beside its context.** Don't make the user go elsewhere to decide something they can only understand here.
9. **Offer "other" where the options may be incomplete.** Closed lists are fine when they cover every case; otherwise let the user type their own answer.
10. **Follow conventions the user already knows, starting with the product's own controls.** Every button, menu, field, row and toggle is drawn from the product's standard controls. When a screen seems to need a different look, it becomes a variant of the standard control, not a new control. A new control is only for something truly different in what it does, and then it becomes a standard one. In a tool, the product's personality gets type, palette, density and one named signature move; layout, navigation and controls stay standard. Name the move so later work protects it instead of adding a second. Beyond the product, borrow colour, layout and interaction patterns from products the user already uses. Anything novel must be worth the cost of learning it.
11. **Controls stay put when toggled.** Tabs, segmented pickers and switches must not jump to a new position, resize, or wrap onto another line when their state changes. Keep adjacent headings, labels and control widths stable across every state so the control stays under the pointer.

## Mockups

12. **Make mockups realistic.** Use plausible content, not placeholder filler, and get overflow, truncation and spacing right. Draw each state separately: empty, in use, filled but idle, and error where it applies. An error with a way out shows it as a control ("Try again"), not more words. Draw each control's states too: pressed, keyboard focus and disabled. Something running and something finished must differ in more than colour. Every looping animation (a pulse, a spinner) has a still version for Reduce Motion.
13. **Add cheap delight.** Small touches that respond to context, such as time of day, dates or personal events, are welcome when they cost little.

## Running design rounds

14. **Talk it through, then see it, then build it.** Agree the concept in conversation, test it in visual mockups, and write production code only after that.
15. **Explore wide, then cut fast.** Show several genuinely different options, each different at thumbnail size and named in plain words a non-designer would use. One is always the usual: the standard version of this kind of screen, done properly with no twist. Let the user choose, and delete the losers so later rounds aren't cluttered.
16. **Organise rounds into pages, with one approved page.**
    - Each working page covers one decision round or one component group; feedback and changes happen there.
    - One approved page holds the final state of every signed-off component. A component moves there only when the user agrees, and changes there only after an agreed change.
    - New rounds build from the approved page. Feedback already given is applied going forward and never needs repeating.

## Before showing a screen

- Count distinct font sizes and weights (principle 5).
- Read it top to bottom as the user would: is the most important thing first and largest (6)?
- For each element, ask whether this user needs it here (1–3).
- Check every state you drew for overflow and truncation, and every control for its pressed, focus and disabled looks (12).
- Find every control that isn't one of the product's standard controls or a variant of one, and justify it or replace it (10).
- Toggle every tab, picker and switch and verify the control does not move, resize, or rewrap (11).
