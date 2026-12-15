# RPF Loader VI 0.1.0-alpha.1

[Český návod](#instalace)

## Installation

This Windows x64 preview loads simple test packages into a plugin registry. It does not register game vehicles. Use offline story mode. You need a working ViceHook installation with ASI support. Kerosene is optional. No Python or compiler is needed for the ZIP.

1. Exit the game. If updating, back up your existing loader and packs.
2. Download **RPF-Loader-VI-0.1.0-alpha.1.zip** from [Releases](https://github.com/Nazzgy/RPF-Loader-VI/releases/tag/v0.1.0-alpha.1). The source code downloads do not contain the compiled plugin.
3. Extract the ZIP to a temporary directory. Copy the contents of its `mods` folder into the launcher's existing `mods` folder next to `ViceHook.dll`. In Gimzzy this is beside the launcher, outside the game data folder. Avoid a nested `mods/mods` folder.
4. Start the game normally. Wait for story mode and the first script tick. Shader preparation may delay the first tick.
5. Check the newest session in `mods/ViceHook.log` for `plugin RpfLoaderVI.asi loaded`. Then check `mods/RpfLoaderVI/loader.log` for `loaded "sample.rpf" entries=1` and `sample_read=1 scope=plugin`. This confirms that the plugin read the marker. It adds no menu or spawnable car.

```text
mods/
  ViceHook.dll         (already installed)
  Kerosene.asi         (optional, already installed)
  RpfLoaderVI.asi
  RpfLoaderVI/
    sample.rpf
```

**Troubleshooting**. If the first log entry is missing, verify the ASI location and ViceHook setup. If only the second is missing, check the exact directory name and write access. A rejected pack may contain unsupported data or duplicate keys. This version only supports the [documented plain subset](https://github.com/Nazzgy/RPF-Loader-VI#supported-packages). Keep original game archives outside the plugin directory.

**Uninstall**. Exit the game, remove `RpfLoaderVI.asi`, then remove the included sample and log. Keep any personal packs. Leave ViceHook and other plugins in place.

## Instalace

Pro Windows x64 a offline příběhový režim potřebuješ funkční ViceHook s podporou ASI. Kerosene je volitelný. ZIP nevyžaduje Python ani kompilátor.

1. Zavři hru. Při aktualizaci si zazálohuj předchozí plugin a vlastní balíčky.
2. Z [vydání na GitHubu](https://github.com/Nazzgy/RPF-Loader-VI/releases/tag/v0.1.0-alpha.1) stáhni **RPF-Loader-VI-0.1.0-alpha.1.zip**. Archiv „Source code“ neobsahuje zkompilovaný plugin.
3. ZIP rozbal bokem. Obsah složky `mods` zkopíruj do existující složky `mods` u launcheru Gimzzy. Soubor `RpfLoaderVI.asi` patří vedle `ViceHook.dll`. Zkontroluj cestu `mods/RpfLoaderVI/sample.rpf`. Nevytvářej `mods/mods`.
4. Spusť příběhový režim a počkej na dokončení přípravy shaderů a spuštění herních skriptů.
5. V poslední relaci v `mods/ViceHook.log` vyhledej `plugin RpfLoaderVI.asi loaded`. V `mods/RpfLoaderVI/loader.log` ověř `loaded "sample.rpf" entries=1` a `sample_read=1 scope=plugin`.

Test potvrzuje přečtení balíčku pluginem. Ve hře se neobjeví nové menu ani auto. Pokud chybí první záznam, zkontroluj ViceHook a umístění ASI. Pokud chybí druhý, ověř název složky a oprávnění k zápisu. Tato verze podporuje jen jednoduché balíčky ve formátu ukázky. Původní archivy hry sem nekopíruj.

**Odinstalace**. Po zavření hry odeber `RpfLoaderVI.asi`, ukázkový soubor a log loaderu. Vlastní balíčky, ViceHook i ostatní pluginy ponech.
