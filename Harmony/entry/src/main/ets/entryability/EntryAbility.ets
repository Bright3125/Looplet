import { UIAbility } from '@kit.AbilityKit';
import { window } from '@kit.ArkUI';
import { BusinessError } from '@kit.BasicServicesKit';

export default class EntryAbility extends UIAbility {
  onWindowStageCreate(stage: window.WindowStage): void {
    try {
      stage.loadContent('pages/Index', (err: BusinessError) => {
        if (err && err.code) {
          console.error('Failed to open player page, error code ' + err.code);
        }
      });
    } catch {
      console.error('Could not load player page');
    }
  }
}
