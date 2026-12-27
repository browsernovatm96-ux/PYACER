# PyAcer Pro

Cross-platform Python desktop system monitor built with PySide6 and psutil.

## Run from source

```bash
python -m pip install -r requirements.txt
python main.py
```

## Build locally

**Windows (PowerShell):** `./build_windows.ps1` — creates `dist/PyAcer.exe`.

**Linux:** `chmod +x build_linux.sh && ./build_linux.sh` — creates `dist/PyAcer` and `dist/run-pyacer.sh`.

PyInstaller builds are platform-specific: build the Windows executable on Windows and the Linux binary on Linux. The Linux binary may depend on system libraries available on the target distribution.

## Publish on GitHub

1. Create a GitHub repository named `pyacer` and push this folder's contents to its `main` branch.
2. Create and push a version tag, for example `git tag v1.0.0` then `git push origin v1.0.0`.
3. GitHub Actions builds Windows and Linux packages and attaches them to a GitHub Release. Check the Actions tab for build results.

## Publish the website on Netlify

The static website is in `site/`. In Netlify choose **Add new project → Import an existing project**, select this GitHub repository, set base directory to `site`, leave build command empty, and set publish directory to `.`.

Before publishing, replace `YOUR_GITHUB_USERNAME` in `site/index.html` with the actual GitHub account or organization name. After connecting the repository, Netlify redeploys when website files are pushed.

## Notes

- The desktop app is not hosted or run by Netlify; GitHub Releases distribute the installers/packages.
- Linux `.sh` file is a launcher for the packaged Linux binary, not a Windows installer.
- Review cleanup selections before removing files. Test builds on the target Windows/Linux versions before public distribution.
