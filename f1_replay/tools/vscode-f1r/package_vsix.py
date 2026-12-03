"""Build the extension's .vsix without npm or network access.

A .vsix is a ZIP with [Content_Types].xml, extension.vsixmanifest and an
extension/ folder. Run from this folder:  python package_vsix.py
"""

from __future__ import annotations

import json
import zipfile
from pathlib import Path
from xml.sax.saxutils import escape

HERE = Path(__file__).resolve().parent
FILES = ["package.json", "readme.md", "CHANGELOG.md", "language-configuration.json",
         "icons/f1-logo.png", "syntaxes/f1r.tmLanguage.json",
         "src/extension.js", "src/f1rReader.js", "src/render.js", "src/zip.js"]
CONTENT_TYPES = {".json": "application/json", ".md": "text/markdown", ".png": "image/png",
                 ".js": "application/javascript", ".vsixmanifest": "text/xml"}


def manifest(pkg: dict) -> str:
    return f"""<?xml version="1.0" encoding="utf-8"?>
<PackageManifest Version="2.0.0" xmlns="http://schemas.microsoft.com/developer/vsx-schema/2011" xmlns:d="http://schemas.microsoft.com/developer/vsx-schema-design/2011">
  <Metadata>
    <Identity Language="en-US" Id="{escape(pkg['name'])}" Version="{escape(pkg['version'])}" Publisher="{escape(pkg['publisher'])}" />
    <DisplayName>{escape(pkg['displayName'])}</DisplayName>
    <Description xml:space="preserve">{escape(pkg['description'])}</Description>
    <Tags>{escape(','.join(pkg.get('keywords', [])))},__ext_f1r</Tags>
    <Categories>{escape(','.join(pkg['categories']))}</Categories>
    <GalleryFlags>Public</GalleryFlags>
    <Properties>
      <Property Id="Microsoft.VisualStudio.Code.Engine" Value="{escape(pkg['engines']['vscode'])}" />
      <Property Id="Microsoft.VisualStudio.Code.ExtensionDependencies" Value="" />
      <Property Id="Microsoft.VisualStudio.Code.ExtensionPack" Value="" />
      <Property Id="Microsoft.VisualStudio.Code.ExtensionKind" Value="workspace" />
      <Property Id="Microsoft.VisualStudio.Services.GitHubFlavoredMarkdown" Value="true" />
    </Properties>
    <License>extension/LICENSE.txt</License>
    <Icon>extension/icons/f1-logo.png</Icon>
  </Metadata>
  <Installation>
    <InstallationTarget Id="Microsoft.VisualStudio.Code" />
  </Installation>
  <Dependencies />
  <Assets>
    <Asset Type="Microsoft.VisualStudio.Code.Manifest" Path="extension/package.json" Addressable="true" />
    <Asset Type="Microsoft.VisualStudio.Services.Content.Details" Path="extension/readme.md" Addressable="true" />
    <Asset Type="Microsoft.VisualStudio.Services.Content.Changelog" Path="extension/CHANGELOG.md" Addressable="true" />
    <Asset Type="Microsoft.VisualStudio.Services.Content.License" Path="extension/LICENSE.txt" Addressable="true" />
    <Asset Type="Microsoft.VisualStudio.Services.Icons.Default" Path="extension/icons/f1-logo.png" Addressable="true" />
  </Assets>
</PackageManifest>
"""


def main() -> None:
    pkg = json.loads((HERE / "package.json").read_text(encoding="utf-8"))
    out = HERE / f"{pkg['name']}-{pkg['version']}.vsix"
    licence = HERE.parents[2] / "LICENSE"
    types = dict(CONTENT_TYPES, **{".txt": "text/plain"})
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("[Content_Types].xml",
                    '<?xml version="1.0" encoding="utf-8"?>\n'
                    '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
                    + "".join(f'<Default Extension="{ext[1:]}" ContentType="{ct}" />'
                              for ext, ct in types.items())
                    + "</Types>")
        zf.writestr("extension.vsixmanifest", manifest(pkg))
        for name in FILES:
            zf.write(HERE / name, f"extension/{name}")
        zf.write(licence, "extension/LICENSE.txt")
    print(out)


if __name__ == "__main__":
    main()
