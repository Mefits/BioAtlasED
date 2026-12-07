# Rebuilding the Windows release

This folder contains the Editorial 02 changes to the official v0.5.6 Windows x64 distribution. The upstream Python/Qt runtime and launcher are reused unchanged. The application source is included in the resulting ZIP under `BioAtlasED/app/`.

1. Download BioAtlasED-v0.5.6-Windows-x64.zip from https://github.com/Mefits/BioAtlasED/releases/tag/v0.5.6.
2. Run `python build.py BioAtlasED-v0.5.6-Windows-x64.zip BioAtlasED-v0.5.7-Windows-x64.zip` (Python 3.10+).
3. Extract the result. For the offline regression test, set QT_QPA_PLATFORM=offscreen and QT_QUICK_BACKEND=software, and run the packaged runtime's `python.exe test_route.py <extracted-path>/BioAtlasED/app --shots <temporary-output>`. The test uses a throwaway database and never links to Elite or EDDN.
