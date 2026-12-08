# iOS scene migration validation

The project still targets iOS 16.0. The SDK used to build Runner is separate:
Apple requires scene adoption for apps built with the iOS 27 SDK. Follow
[Apple's migration note](https://developer.apple.com/documentation/technotes/tn3187-migrating-to-the-uikit-scene-based-life-cycle)
and [Flutter's custom application delegate guide](https://docs.flutter.dev/release/breaking-changes/uiscenedelegate).

## Unsigned verification on a Mac

Use the project Flutter version (3.47.5) and explicitly select Xcode 27 with
its iOS and watchOS components. Do not sign, publish, or pass account secrets
for this check.

```sh
xcodebuild -version
xcrun --sdk iphoneos --show-sdk-version
flutter pub get
flutter precache --ios
(cd ios && pod install)
flutter build ios --release --no-codesign
python3 tool/check_ios_scene.py --app build/ios/iphoneos/Runner.app
```

The Apple Watch target can require a paired simulator destination. Use an
available iPhone simulator (and watch runtime when required) for these UI
checks, or use the same list on an authorized test phone:

1. Terminate Runner, then open it from the Home Screen. Verify the main
   screen appears, not a blank screen or a missing-channel error.
2. Terminate Runner again and open `nfctagmaster://write` (or use its Widget
   button). The write screen should open once. With Runner warm or in the
   background, open `nfctagmaster://history`; the history screen should open
   once. Verify case-insensitive supported hosts and ignore unsupported actions.
3. Exercise a Siri/Shortcuts intent as well as the Widget route; the former
   uses a process notification instead of an incoming URL.
4. With the app lock enabled and synthetic history visible, check that the
   app switcher hides it and the cover clears on activation while Dart still
   enforces any required unlock. A transient Face ID/NFC prompt should not
   bring up the blur unless the app actually backgrounds.
5. On a physical NFC-capable iPhone, read, write and cancel against a
   disposable test tag. Verify an operation can start again after cancel.
   A simulator cannot validate NFC hardware or its system sheet.

The source manifest can be checked without Xcode using
`python3 tool/check_ios_scene.py`. That check does not prove compilation,
runtime launch, Widget delivery, background privacy, or physical NFC.
