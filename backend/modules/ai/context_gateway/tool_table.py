"""Shows the Gateway's tools as a table. In a terminal it is a text table. In a notebook it is a table you can scroll, and open a tool
to read what each of its arguments means. Nothing here talks to the Gateway: it only shows the tools it is given."""

import html
import textwrap


def first_paragraph(text: str) -> str:
    """A tool's description can be long. The table shows only its first paragraph, on one line."""

    paragraph = text.strip().split("\n\n")[0]
    return " ".join(paragraph.split())


def read_tools(tools: list) -> list[dict]:
    """
    Turn the tools into plain rows to show: the name, the description, and for each argument its name, its type, whether the tool
    needs it, and what it means.
    """

    rows = []
    for tool in tools:
        required_names = tool.args_schema.get("required", [])

        arguments = []
        for argument_name, argument in tool.args.items():
            arguments.append(
                {
                    "name": argument_name,
                    "type": argument.get("type", "any"),
                    "required": argument_name in required_names,
                    "description": " ".join((argument.get("description") or "").split()),
                }
            )

        rows.append({"name": tool.name, "description": first_paragraph(tool.description), "arguments": arguments})
    return rows


# ---------- as text, for a terminal ----------


def text_cell_for_arguments(arguments: list[dict]) -> list[str]:
    """The lines of the Arguments cell: each argument on a line, with what it means under it."""

    lines = []
    for argument in arguments:
        line = f"{argument['name']}: {argument['type']}"
        if argument["required"]:
            line += " (required)"
        lines.append(line)
        for description_line in textwrap.wrap(argument["description"], width=58):
            lines.append("  " + description_line)
    return lines


def print_text_table(rows: list[dict]) -> None:
    """Print a table with a border. A row is as tall as its tallest cell."""

    headers = ["Tool", "Description", "Arguments"]

    cells_of_rows = []
    for row in rows:
        name = [row["name"]]
        description = textwrap.wrap(row["description"], width=60)
        arguments = text_cell_for_arguments(row["arguments"])
        cells_of_rows.append([name, description, arguments])

    widths = []
    for column, header in enumerate(headers):
        widest = len(header)
        for cells in cells_of_rows:
            for line in cells[column]:
                widest = max(widest, len(line))
        widths.append(widest)

    border = "+" + "+".join("-" * (width + 2) for width in widths) + "+"

    def print_line(texts: list[str]) -> None:
        padded = []
        for width, text in zip(widths, texts):
            padded.append(" " + text.ljust(width) + " ")
        print("|" + "|".join(padded) + "|")

    print(border)
    print_line(headers)
    print(border)
    for cells in cells_of_rows:
        height = max(len(cell) for cell in cells)
        for line_number in range(height):
            texts = []
            for cell in cells:
                texts.append(cell[line_number] if line_number < len(cell) else "")
            print_line(texts)
        print(border)


# ---------- as a table in a notebook ----------

STYLE = """
<style>
  .gateway-tools { max-height: 520px; overflow: auto; border: 1px solid #8884; }
  .gateway-tools table { border-collapse: collapse; width: 100%; }
  /* JupyterLab right-aligns table headers and numbers, so the left alignment has to win over its style */
  .gateway-tools th, .gateway-tools td { border: 1px solid #8884; padding: 6px 10px; text-align: left !important; vertical-align: top; }
  .gateway-tools thead th { background: #8883; }
  .gateway-tools caption { text-align: left; padding: 6px 10px; font-weight: bold; }
  .gateway-tools details table { margin-top: 6px; }
  /* The tool name is narrow, the description keeps its width, and the arguments get the rest */
  .gateway-tools > table { table-layout: fixed; }
  .gateway-tools > table > tbody > tr > th { overflow-wrap: anywhere; }
</style>
"""


def html_table_for_arguments(arguments: list[dict]) -> str:
    """The small table inside a tool's row: one line for each argument."""

    lines = ["<table>", "<thead><tr><th>Argument</th><th>Type</th><th>Required</th><th>What it means</th></tr></thead>", "<tbody>"]
    for argument in arguments:
        required = "yes" if argument["required"] else "no"
        lines.append(
            f"<tr><th scope='row'>{html.escape(argument['name'])}</th><td>{html.escape(argument['type'])}</td>"
            f"<td>{required}</td><td>{html.escape(argument['description'])}</td></tr>"
        )
    lines += ["</tbody>", "</table>"]
    return "".join(lines)


def html_table(rows: list[dict]) -> str:
    """The whole table: a row for each tool, with its arguments inside a section you can open."""

    lines = [STYLE, "<section class='gateway-tools'>", "<table>", f"<caption>The Gateway has {len(rows)} tools</caption>"]
    lines.append("<colgroup><col style='width: 20%'><col style='width: 30%'><col style='width: 50%'></colgroup>")
    lines.append("<thead><tr><th>Tool</th><th>Description</th><th>Arguments</th></tr></thead>")
    lines.append("<tbody>")
    for row in rows:
        count = len(row["arguments"])
        label = "1 argument" if count == 1 else f"{count} arguments"
        lines.append(
            f"<tr><th scope='row'>{html.escape(row['name'])}</th><td>{html.escape(row['description'])}</td>"
            f"<td><details><summary>{label}</summary>{html_table_for_arguments(row['arguments'])}</details></td></tr>"
        )
    lines += ["</tbody>", "</table>", "</section>"]
    return "\n".join(lines)


# ---------- choosing where to show it ----------


def is_notebook() -> bool:
    """True when the code runs in a Jupyter notebook, and false in a terminal or in a script."""

    try:
        from IPython import get_ipython

        shell = get_ipython()
    except ImportError:
        return False
    return shell is not None and shell.__class__.__name__ == "ZMQInteractiveShell"


def show_tools(tools: list) -> None:
    """Show the tools: as a table you can scroll in a notebook, and as a text table in a terminal."""

    rows = read_tools(tools)

    if is_notebook():
        # Imported here, because the running shop does not install IPython. Only the notebook has it.
        from IPython.display import HTML, display

        display(HTML(html_table(rows)))
        return

    print(f"The Gateway has {len(rows)} tools:\n")
    print_text_table(rows)
