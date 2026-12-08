import Flutter
import UIKit

class SceneDelegate: FlutterSceneDelegate {
    private var appDelegate: AppDelegate? {
        UIApplication.shared.delegate as? AppDelegate
    }

    override func sceneWillResignActive(_ scene: UIScene) {
        appDelegate?.showPrivacyCover(in: window)
        super.sceneWillResignActive(scene)
    }

    override func sceneDidEnterBackground(_ scene: UIScene) {
        appDelegate?.showPrivacyCover(in: window, force: true)
        super.sceneDidEnterBackground(scene)
    }

    override func sceneDidBecomeActive(_ scene: UIScene) {
        super.sceneDidBecomeActive(scene)
        appDelegate?.removePrivacyCover()
    }

    override func sceneDidDisconnect(_ scene: UIScene) {
        super.sceneDidDisconnect(scene)
        appDelegate?.removePrivacyCover()
    }
}
