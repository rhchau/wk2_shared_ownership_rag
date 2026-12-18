"""Streamlit controls for editing and inspecting local drafts."""

import streamlit as st

from . import calculator, chat, export, extraction, guide, lookup, store
from .examples import CEDAR, MAPLE, examples
from .guide import field_name
from .sheets import (CATALOG, CONTEXT, INPUTS, Assumption, Sheet, Term, cost_summary,
                     display, loan_details, rows)


def label(sheet):
    prefix = "Example · " if sheet.sheet_id in (CEDAR, MAPLE) else ""
    return f"{prefix}{sheet.name} · r{sheet.revision} · {sheet.sheet_id[:8]}"


def activate(sheet, page):
    st.session_state.draft = sheet
    st.session_state.next_page = page
    st.session_state.editor_version = st.session_state.get("editor_version", 0) + 1
    st.rerun()


def term_editor(sheet, key, prefix):
    definition = CATALOG[key]
    current = sheet.terms[key]
    preview = st.session_state.get("preview")
    if preview and preview[0] == preview_identity("Structure & Create", sheet, key):
        current = preview[1]
        prefix += "_preview"
        st.caption("Chat preview · Use Confirm term to accept form edits or discard the preview in chat.")
    kind = definition["type"]
    st.caption(f"{definition['category']} · {definition['validation']} · Current status: {current.status}")
    if key == "ACQ-02":
        st.caption("Internal payment split only. Lender obligations are separate.")
    if key == "DIS-03":
        st.caption("Applies to positive hypothetical net proceeds only.")
    with st.form(prefix):
        def input_value(name, existing):
            if kind.startswith("enum"):
                options = definition["allowed"]
                selected = options.index(existing) if existing is not None else None
                return st.selectbox(name, options, index=selected)
            unit = "%" if kind == "percent_pair" else "USD"
            initial = guide.grouped_dollars(existing) if existing and unit == "USD" else existing
            return st.text_input(f"{name} ({unit})", initial or "").strip() or None

        if kind.endswith("_pair"):
            value = {}
            for party, column in zip(("A", "B"), st.columns(2)):
                with column:
                    value[party] = input_value(f"{party} · {sheet.participants[party]}",
                                               (current.value or {}).get(party))
        else:
            value = input_value(definition["name"], current.value)
        note = st.text_input("Optional note or condition", current.note)
        buttons = st.columns(4)
        with buttons[0]:
            propose = st.form_submit_button("Keep proposal")
        with buttons[1]:
            confirm = st.form_submit_button("Confirm term", type="primary")
        with buttons[2]:
            clear = st.form_submit_button("Clear answer")
        with buttons[3]:
            na = st.form_submit_button("Mark not applicable")
    if propose or confirm or clear or na:
        if clear or na:
            candidate = Term(status="not_applicable" if na else "unanswered", note=note if na else "")
        else:
            if kind == "usd_pair":
                value = {p: guide.dollars(v) if v else None for p, v in value.items()}
            candidate = Term(value, "confirmed" if confirm else "proposed", note)
        sheet.set_term(key, candidate)
        activate(sheet, "Structure & Create")


def assumption_editor(sheet, key, prefix):
    current = sheet.context[key]
    preview = st.session_state.get("preview")
    if preview and preview[0] == preview_identity("Structure & Create", sheet, key):
        current = preview[1]
        prefix += "_preview"
        st.caption("Chat preview · Confirm to use this amount.")
    if key == "sale_price":
        st.caption("Confirming the sale price generates classroom costs and replaces previous cost assumptions.")
    with st.form(prefix):
        raw = st.text_input(f"{field_name(key)} (USD)", guide.grouped_dollars(current.value) if current.value else "")
        confirm = st.form_submit_button("Confirm assumption", type="primary")
        clear = st.form_submit_button("Clear assumption")
    if confirm or clear:
        item = Assumption(current.period) if clear else Assumption(current.period, guide.dollars(raw.strip()), "confirmed")
        sheet.set_context(key, item)
        if confirm:
            target = guide.next_field(sheet, key)
            if target in INPUTS:
                st.session_state.jump = target
        activate(sheet, "Structure & Create")


def demo_summary(sheet):
    if sheet.context["purchase_price"].value is not None and (sheet.demo_rates or sheet.context["sale_price"].value is None):
        st.info(loan_details(sheet)[1])
    if sheet.demo_rates and sheet.context["sale_price"].value is not None:
        st.caption("Classroom examples based on assumed sale price. Rates are fixed for this draft. "
                   "The cap includes one year of recurring costs. No financing payment for a zero loan.")
        for key, rate in sheet.demo_rates.items():
            amount = sheet.context[key].value
            monthly = sheet.context[key].period == "monthly"
            basis = "annually" if monthly else "once"
            if key == "financing" and sheet.context["initial_loan"].value == "0.00":
                rate = 0
            st.text(f"{field_name(key)} · {rate / 100:.2f}% {basis} · "
                    f"${guide.grouped_dollars(amount)}{' per month' if monthly else ''}")
        st.text(cost_summary(sheet))


def editor():
    if "draft" not in st.session_state:
        st.session_state.draft = Sheet("Untitled draft")
    sheet = st.session_state.draft
    version = st.session_state.get("editor_version", 0)
    st.subheader("Working copy")
    st.caption("Apply each change before switching fields. Skip any field by leaving it unanswered. "
               "Save a revision below to keep your work after closing the session.")
    with st.expander("Draft name and fictional owners", expanded=sheet.name == "Untitled draft"), st.form(f"details_{version}"):
        name = st.text_input("Draft name", sheet.name)
        aliases = {p: st.text_input(f"Fictional alias {p}", sheet.participants[p]) for p in ("A", "B")}
        if st.form_submit_button("Apply draft details"):
            if not name.strip() or not all(a.strip() for a in aliases.values()):
                st.error("Enter a draft name and both aliases.")
            else:
                sheet.name, sheet.participants = name.strip(), aliases
                activate(sheet, "Structure & Create")
    phase = st.radio("Lifecycle", ["Acquisition", "Tenure", "Disposition", "Assumptions"],
                     horizontal=True, key="phase")
    keys = list(INPUTS) if phase == "Assumptions" else [
        k for k, d in CATALOG.items() if d["lifecycle"] == phase]
    key = st.selectbox("Field", keys, format_func=field_name, key=f"field_{phase}")
    prefix = f"edit_{version}_{key}"
    try:
        if key in CATALOG:
            term_editor(sheet, key, prefix)
        else:
            assumption_editor(sheet, key, prefix)
    except (ValueError, OSError) as exc:
        st.error(str(exc))
    if phase == "Assumptions":
        demo_summary(sheet)
    st.subheader("Draft review")
    st.text(f"{sheet.name} · A {sheet.participants['A']} · B {sheet.participants['B']}")
    st.dataframe(list(rows(sheet)), hide_index=True)
    st.caption("Only applied details, proposals and confirmed changes above will be saved.")
    if st.button("Save revision", type="primary"):
        saved = store.save(sheet)
        st.session_state.open_id = (saved.sheet_id, saved.revision)
        activate(saved, "Review & Analyze")
    if st.checkbox("Discard this working copy"):
        if st.button("Start new draft"):
            activate(Sheet("Untitled draft"), "Structure & Create")
    return sheet, key, None


def review(records):
    ids = {(s.sheet_id, s.revision): s for s in records}
    selected = st.selectbox("Saved revision", list(ids), format_func=lambda k: label(ids[k]), key="open_id")
    sheet = ids[selected]
    st.text(f"A · {sheet.participants['A']}     B · {sheet.participants['B']}     USD · Primary residence")
    markdown, record = export.downloads(sheet)
    stem = f"draft-{sheet.sheet_id}-r{sheet.revision}"
    with st.container(horizontal=True):
        st.download_button("Download Markdown", markdown, stem + ".md", "text/markdown", on_click="ignore")
        st.download_button("Download JSON", record, stem + ".json", "application/json", on_click="ignore")
    st.caption("Educational draft · Opening or cloning replaces the working copy in Structure & Create.")
    if sheet.sheet_id in (CEDAR, MAPLE):
        st.info("Read-only example. Ask “What does equity mean?” or “Who pays for utilities?” "
                "Clone to edit and save your own copy.")
    elif st.button("Open for editing"):
        activate(store.load(*selected), "Structure & Create")
    if st.button("Clone as new draft"):
        activate(sheet.clone(sheet.name + " copy"), "Structure & Create")
    key = st.selectbox("Inspect a field", [*CATALOG, *CONTEXT], format_func=field_name)
    st.text(lookup.fact(sheet, key))
    st.subheader("Financial illustrations")
    st.caption("USD · Recurring categories are monthly. A rounds half-up to cents and B receives the balance.")
    results = calculator.calculate(sheet)
    st.dataframe([{"Measure": r.label, "Total": calculator.money(r.total),
                   "A": calculator.money(r.a), "B": calculator.money(r.b), "Status": r.status}
                  for r in results.values()], hide_index=True)
    with st.expander("Inputs and formulas"):
        for r in results.values():
            st.text(f"{r.label} · {r.formula or r.status}")
        demo_summary(sheet)
    st.caption(calculator.LIMITS)
    st.subheader("Terms and inputs")
    st.dataframe(list(rows(sheet)), hide_index=True)
    return sheet, key, None


def compare(records):
    if len({s.sheet_id for s in records}) < 2:
        st.info("Save two distinct drafts to compare them. You can clone an existing revision.")
        return
    left = st.selectbox("Left revision", records, format_func=label)
    right = st.selectbox("Right revision", [s for s in records if s.sheet_id != left.sheet_id],
                         format_func=label)
    for side, sheet in (("Left", left), ("Right", right)):
        st.text(f"{side} · {label(sheet)} · A {sheet.participants['A']} · B {sheet.participants['B']}")
    st.caption("Compared by A/B role. Unresolved means at least one side has no confirmed value.")
    key = st.selectbox("Compare a field", [*CATALOG, *CONTEXT], format_func=field_name)
    st.dataframe(list(rows(left, right)), hide_index=True)
    st.subheader("Financial comparison")
    st.caption("USD · Recurring categories are monthly. Changes are right minus left by owner. "
               "A dash means unavailable, unallocated or incomparable. Check the Basis column.")
    st.dataframe(list(calculator.comparison(left, right)), hide_index=True)
    st.caption(calculator.LIMITS)
    return left, key, right


def confirm_and_continue(sheet, key, candidate, target, turns):
    extra = ""
    if key in INPUTS:
        confirmed = Assumption(CONTEXT[key][1], candidate.value, "confirmed")
        sheet.set_context(key, confirmed)
        if key == "purchase_price":
            extra = "\n" + loan_details(sheet)[1]
        if key == "sale_price":
            extra = "\n" + cost_summary(sheet)
        if target not in INPUTS:
            target = None
    else:
        confirmed = Term(candidate.value, "confirmed", candidate.note)
        sheet.set_term(key, confirmed)
    turns.append(("Confirm and continue", f"Confirmed {field_name(key)} · {display(key, confirmed)}"
                  + extra
                  + (f"\nNext up: {field_name(target)}" if target else "\nReview and save your draft."), None))
    st.session_state.pop("preview", None)
    if target:
        st.session_state.jump = target
    activate(sheet, "Structure & Create")


def preview_identity(page, sheet, key):
    return (page, sheet.sheet_id, sheet.revision, key, st.session_state.get("editor_version", 0))


def conversation(page, show_reply, sheet, key, other):
    editing = page == "Structure & Create"
    scope = (page, sheet.sheet_id, sheet.revision,
             (other.sheet_id, other.revision) if other else None)
    histories = st.session_state.setdefault("guide_turns", {})
    turns = histories.setdefault(scope, [])
    title = label(sheet) if not editing else f"{sheet.name} · working copy"
    if editing and sheet.revision:
        title += f" from r{sheet.revision}"
    st.text(title + (f" vs {label(other)}" if other else ""))
    st.caption(field_name(key))
    identity = preview_identity(page, sheet, key)
    preview = st.session_state.get("preview")
    if preview and preview[0] != identity:
        st.session_state.pop("preview")
        preview = None
    pending = preview[1] if preview else None
    skip_note = preview[2] if preview else False
    target = None
    if editing:
        target = guide.next_field(sheet, key)
        count = sum(v.status in ("confirmed", "not_applicable") for v in sheet.terms.values())
        st.progress(count / len(CATALOG), text=f"{count} of {len(CATALOG)} terms confirmed or marked N/A")
        item = (sheet.terms | sheet.context)[key]
        if not pending:
            if item.status in ("confirmed", "not_applicable"):
                st.write(f"Ready to move on to {field_name(target)}? Type “next”." if target
                         else "There are no more unanswered fields. Review your proposals and save the draft.")
            else:
                st.write(guide.prompt(key))
        st.text(f"{item.status.capitalize()} · {display(key, item)}")
        kind = CATALOG.get(key, {}).get("type")
        if kind == "usd_pair":
            st.caption("Try “A will contribute 100K, and B will contribute 200K.”")
        elif kind == "percent_pair":
            st.caption("Type a split such as 60/40 in A/B order, or use the form.")
        elif kind in ("enum", "enum_pair"):
            choices = ", ".join(CATALOG[key]["allowed"])
            example = " Use A: option, B: option." if kind == "enum_pair" else ""
            st.caption(f"Type a listed choice or use the form. Options: {choices}.{example}")
        else:
            st.caption("Enter USD here or in the form, for example $600,000 or 600K.")
    elif other:
        st.write("Ask “What’s different?”, “Compare equity” or “Compare monthly costs”.")
    else:
        st.write("Ask “What is our equity split?”, “Monthly costs”, “Annual costs” or “Net sale proceeds”.")

    with st.container(horizontal=True):
        explain = key in CATALOG and st.button("Explain this term")
        if st.button("What's missing?"):
            turns.append(("What's missing?", guide.summary(sheet, other, missing=True), None))
        if other and st.button("Show differences"):
            turns.append(("Show differences", guide.summary(sheet, other), None))
        if st.button("Clear chat"):
            turns.clear()
            st.session_state.pop("preview", None)
            st.rerun()

    if st.session_state.get("guide_scope") != scope:
        st.session_state.guide_scope = scope
        st.session_state.guide_reference = False
    educational = st.checkbox("Ask reference cards", key="guide_reference",
                              help="Send your typed question and the active field name to OpenRouter.")
    interpret = False
    if educational:
        st.caption("Reference mode sends your question and field name to OpenRouter. Use fictional details.")
    elif editing:
        interpret = st.checkbox("Interpret free-form replies with AI",
                                value=st.session_state.get("use_extraction", True), key="guide_ai")
        st.session_state.use_extraction = interpret
        st.caption("OpenRouter may receive your reply, active term definition and its current values. "
                   "Use fictional details. Uncheck for local entry." if interpret else
                   "Local entry uses explicit formats. Explain this term sends the catalog topic to OpenRouter.")
    else:
        st.caption("Record questions stay local. Explain this term sends only the term name.")
    question = st.chat_input("Ask about the reference material" if educational else "Ask your guide",
                             key="guide_input", max_chars=1000)
    if explain or question:
        command = (question or "").lower().replace("’", "'").strip(" .?!")
        if key in CATALOG and command in ("explain", "explain this", "explain this term",
                                           "what does this mean", "what does that mean"):
            explain = not educational
        try:
            if explain or educational:
                query = f"What does {CATALOG[key]['name']} mean in this class model?" if explain else question
                with st.spinner("Checking the educational cards…"):
                    reply = chat.ask(query) if explain else chat.ask(query, field_name(key))
                turns.append((query, "", reply))
            elif pending and command in ("confirm", "confirm and continue", "confirm and next", "confirm and move on"):
                confirm_and_continue(sheet, key, pending, target, turns)
            elif pending and key in INPUTS and command in ("skip", "next", "what's next", "no", "yes"):
                turns.append((question, "Type “confirm” to use this amount or discard the proposal.", None))
            elif pending and key in CATALOG and command in ("skip", "skip note", "no", "no thanks", "next", "what's next", "next unanswered"):
                if not guide.missing(pending):
                    skip_note = True
                    st.session_state.preview = (identity, pending, skip_note)
                turns.append((question, "The required pair is still incomplete." if guide.missing(pending)
                              else "Your preview is ready for confirmation.", None))
            elif pending and key in CATALOG and command in ("yes", "add note", "add a note"):
                turns.append((question, "Type “Note: …” to add details, or “confirm” to accept the preview and continue.", None))
            elif pending and key in CATALOG and command.startswith(("note:", "condition:")):
                note = question.split(":", 1)[1].strip()
                if not note:
                    raise ValueError("Enter a note after the colon or type “skip”.")
                pending.note = note
                turns.append((question, "Note added to the preview.", None))
                st.rerun()
            elif editing and command in ("next", "next unanswered", "skip", "what's next"):
                if target:
                    st.session_state.jump = target
                    st.rerun()
                turns.append((question, "No other unanswered fields. Review proposals before saving.", None))
            else:
                prior = pending
                if editing and not prior and key in CATALOG and item.status == "proposed":
                    prior = item
                candidate = guide.proposal(question, key, prior) if editing else None
                clarification = None
                source = "Local"
                local_query = command in ("what's missing", "what is missing", "what is this",
                                          "show this", "what's pending", "what's unresolved",
                                          "what did we select", "what did we choose", "what did we confirm")
                if "initial loan" in command:
                    local_query = True
                if interpret and not candidate and not local_query:
                    with st.spinner("Interpreting your reply…"):
                        candidate, clarification = extraction.extract(question, key, prior or item)
                    source = "AI"
                if candidate:
                    if key in CATALOG:
                        candidate.note = pending.note if pending else sheet.terms[key].note
                    pending = candidate
                    skip_note = False
                    st.session_state.preview = (identity, candidate, skip_note)
                    answer = f"{source} preview · {field_name(key)} · {display(key, candidate)}"
                    if guide.sole_payer(question.strip().removesuffix("."), key):
                        answer += "\nThis split applies only to this payment category. Other allocations remain unchanged."
                elif clarification:
                    answer = clarification
                elif editing and not interpret and not local_query and not question.endswith("?"):
                    answer = "For local entry, use the format shown above or fill the form. Enable AI for free-form replies."
                else:
                    answer = guide.local_answer(question.replace("’", "'"), sheet, key, other, editing)
                turns.append((question, answer, None))
                if candidate:
                    st.rerun()
        except (ValueError, OSError) as exc:
            st.error(str(exc))

    def show_turn(turn):
        question, answer, reply = turn
        st.chat_message("user").text(question)
        if reply:
            st.caption("Educational reference · Separate from draft values")
            show_reply(reply)
        else:
            st.chat_message("assistant").text(answer)

    if len(turns) > 1:
        with st.expander("Earlier messages"):
            for turn in turns[:-1]:
                show_turn(turn)
    if turns:
        show_turn(turns[-1])
    if editing and target and not pending and st.button("Next unanswered"):
        st.session_state.jump = target
        st.rerun()
    if pending:
        if not turns or not turns[-1][1].endswith(f"{field_name(key)} · {display(key, pending)}"):
            st.text(f"Preview · {field_name(key)} · {display(key, pending)}")
        if key in INPUTS:
            if key == "purchase_price":
                st.info(loan_details(sheet, pending.value)[1])
            if key == "sale_price":
                st.info("Confirm to generate illustrative acquisition and annual costs up to 1% each, plus 2% selling cost.")
            if key == "payoff":
                st.info("Confirm this payoff, then review your draft.")
            action = f"Confirm and continue to {field_name(target)}" if target in INPUTS else "Confirm and review"
            if st.button(action, type="primary"):
                confirm_and_continue(sheet, key, pending, target, turns)
            st.caption("Type “confirm” to accept this amount.")
            if st.button("Discard proposal"):
                st.session_state.pop("preview")
                st.rerun()
            return
        if pending.note:
            st.text(f"Note · {pending.note}")
        st.info(guide.follow_up(key, pending, target, skip_note))
        if not guide.missing(pending):
            if not pending.note and not skip_note and st.button("Skip optional note"):
                st.session_state.preview = (identity, pending, True)
                st.rerun()
            action = f"Confirm and continue to {field_name(target)}" if target else "Confirm and review"
            if st.button(action, type="primary"):
                confirm_and_continue(sheet, key, pending, target, turns)
            st.caption("Type “confirm” to continue. Only Save revision writes a snapshot.")
        if st.button("Keep chat proposal unconfirmed"):
            sheet.set_term(key, pending)
            st.session_state.pop("preview")
            activate(sheet, page)
        if st.button("Discard proposal"):
            st.session_state.pop("preview")
            st.rerun()


def render(page, show_reply):
    st.title(page)
    if "jump" in st.session_state and page == "Structure & Create":
        target = st.session_state.pop("jump")
        phase = CATALOG[target]["lifecycle"] if target in CATALOG else "Assumptions"
        st.session_state.phase = phase
        st.session_state[f"field_{phase}"] = target
    assistant, controls = st.columns([4, 6], gap="large")
    try:
        context = None
        with controls:
            if page == "Structure & Create":
                context = editor()
            else:
                records = store.saved() + examples()
                st.caption("Explore the Cedar and Maple examples or select your own saved revisions.")
                if page == "Review & Analyze":
                    context = review(records)
                else:
                    context = compare(records)
        with assistant:
            st.subheader("Your guide")
            if context:
                conversation(page, show_reply, *context)
            else:
                st.write("Start in Structure & Create. I can help you work through each term, "
                         "then review a saved revision or compare two drafts.")
                if st.button("Go to Structure & Create"):
                    st.session_state.next_page = "Structure & Create"
                    st.rerun()
    except (ValueError, OSError) as exc:
        st.error(str(exc))
