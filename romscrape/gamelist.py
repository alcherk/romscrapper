"""Generate gamelist.xml for KNULLI/Batocera compatibility."""

import xml.etree.ElementTree as ET
from datetime import datetime
from pathlib import Path
from xml.dom import minidom

from .models import DownloadedAsset, GameMatch, ROMFile


def generate_gamelist_xml(
    rom_root: Path,
    roms_data: list[dict],
) -> None:
    """
    Generate gamelist.xml file in KNULLI/Batocera format.

    Args:
        rom_root: Root directory containing ROMs
        roms_data: List of dicts with ROM metadata
            Each dict should have: rom_filename, game_title, assets, etc.
    """
    # Create root element
    gameList = ET.Element("gameList")

    # Add folder element (metadata for the folder itself)
    folder = ET.SubElement(gameList, "folder")
    ET.SubElement(folder, "path").text = "."
    ET.SubElement(folder, "name").text = rom_root.name

    # Add each game
    for rom_data in roms_data:
        if not rom_data.get("game_title"):
            continue  # Skip games without metadata

        game = ET.SubElement(gameList, "game")

        # Path (relative to gamelist.xml)
        ET.SubElement(game, "path").text = f"./{rom_data['rom_filename']}"

        # Name
        ET.SubElement(game, "name").text = rom_data["game_title"]

        # Add asset paths (relative to gamelist.xml)
        assets = rom_data.get("assets", [])
        for asset in assets:
            local_path = Path(asset.get("local_path", ""))

            # Get relative path from rom_root
            try:
                rel_path = local_path.relative_to(rom_root)
                rel_path_str = f"./{rel_path}"
            except ValueError:
                continue

            # Map asset types to XML elements
            asset_type = asset.get("asset_type", "").lower()

            if "box" in asset_type or "box2d" in asset_type:
                ET.SubElement(game, "image").text = rel_path_str
            elif "screenshot" in asset_type or "ss" in asset_type:
                ET.SubElement(game, "thumbnail").text = rel_path_str
            elif "wheel" in asset_type or "logo" in asset_type:
                ET.SubElement(game, "marquee").text = rel_path_str
            elif "video" in asset_type:
                ET.SubElement(game, "video").text = rel_path_str

        # Optional metadata
        if rom_data.get("match_score"):
            # Add as comment or desc
            desc = f"Matched with {rom_data['match_score']:.1f}% confidence"
            if rom_data.get("match_method"):
                desc += f" ({rom_data['match_method']})"
            ET.SubElement(game, "desc").text = desc

    # Pretty print XML
    xml_str = ET.tostring(gameList, encoding="unicode")
    dom = minidom.parseString(xml_str)
    pretty_xml = dom.toprettyxml(indent="  ")

    # Remove extra blank lines
    pretty_xml = "\n".join([line for line in pretty_xml.split("\n") if line.strip()])

    # Write to file
    gamelist_path = rom_root / "gamelist.xml"
    with open(gamelist_path, "w", encoding="utf-8") as f:
        f.write(pretty_xml)


def update_gamelist_entry(
    rom_root: Path,
    rom_filename: str,
    game_title: str,
    assets: list,
    match_score: float = 0.0,
    match_method: str = "",
    description: str | None = None,
) -> None:
    """
    Update or add a single entry to gamelist.xml.

    Args:
        rom_root: Root directory containing ROMs
        rom_filename: ROM filename
        game_title: Game title
        assets: List of asset dicts
        match_score: Match confidence score
        match_method: Match method (exact/fuzzy)
        description: Game description (if None, uses match info)
    """
    gamelist_path = rom_root / "gamelist.xml"

    # Load existing gamelist or create new
    if gamelist_path.exists():
        tree = ET.parse(gamelist_path)
        gameList = tree.getroot()
    else:
        gameList = ET.Element("gameList")
        # Add folder element
        folder = ET.SubElement(gameList, "folder")
        ET.SubElement(folder, "path").text = "."
        ET.SubElement(folder, "name").text = rom_root.name

    # Find existing game entry or create new
    game = None
    for existing_game in gameList.findall("game"):
        path_elem = existing_game.find("path")
        if path_elem is not None and path_elem.text == f"./{rom_filename}":
            game = existing_game
            break

    if game is None:
        game = ET.SubElement(gameList, "game")
        ET.SubElement(game, "path").text = f"./{rom_filename}"

    # Update name
    name_elem = game.find("name")
    if name_elem is None:
        name_elem = ET.SubElement(game, "name")
    name_elem.text = game_title

    # Clear old asset elements
    for tag in ["image", "thumbnail", "marquee", "video"]:
        elem = game.find(tag)
        if elem is not None:
            game.remove(elem)

    # Add asset paths
    for asset in assets:
        local_path = Path(asset.get("local_path", ""))

        try:
            rel_path = local_path.relative_to(rom_root)
            rel_path_str = f"./{rel_path}"
        except (ValueError, AttributeError):
            continue

        asset_type = asset.get("asset_type", "").lower()

        if "box" in asset_type:
            ET.SubElement(game, "image").text = rel_path_str
        elif "screenshot" in asset_type or "ss" in asset_type:
            ET.SubElement(game, "thumbnail").text = rel_path_str
        elif "wheel" in asset_type or "logo" in asset_type:
            ET.SubElement(game, "marquee").text = rel_path_str
        elif "video" in asset_type:
            ET.SubElement(game, "video").text = rel_path_str

    # Update description
    desc_elem = game.find("desc")
    if desc_elem is None:
        desc_elem = ET.SubElement(game, "desc")

    # Use provided description or fallback to match info
    if description:
        desc_elem.text = description
    else:
        desc = f"Matched with {match_score:.1f}% confidence"
        if match_method:
            desc += f" ({match_method})"
        desc_elem.text = desc

    # Pretty print and save
    xml_str = ET.tostring(gameList, encoding="unicode")
    dom = minidom.parseString(xml_str)
    pretty_xml = dom.toprettyxml(indent="  ")

    # Remove extra blank lines
    pretty_xml = "\n".join([line for line in pretty_xml.split("\n") if line.strip()])

    with open(gamelist_path, "w", encoding="utf-8") as f:
        f.write(pretty_xml)
