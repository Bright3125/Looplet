import { ringtone } from '@kit.RingtoneKit';
import { abilityAccessCtrl } from '@kit.AbilityKit';
import { util } from '@kit.ArkTS';
import { webview } from '@kit.ArkWeb';
import { picker } from '@kit.CoreFileKit';
import { common } from '@kit.AbilityKit';

import { fileIo as fs } from '@kit.CoreFileKit';

class AudioOut {
  private active: boolean = false;
  private file: fs.File | undefined = undefined;
  private status: string = '';
  private size: number = 0;
  private path: string = '';
  begin(path: string): boolean {
    if (this.active) { return false; }
    this.path = path;
    this.active = true;
    this.size = 0;
    this.status = '';
    try {
      this.file = fs.openSync(path, fs.OpenMode.CREATE | fs.OpenMode.WRITE_ONLY | fs.OpenMode.TRUNC);
      return true;
    } catch {
      this.active = false;
      return false;
    }
  }
  append(chunk: string): boolean {
    if (this.file === undefined) { return false; }
    try {
      const bytes = new util.Base64Helper().decodeSync(chunk);
      this.size += bytes.byteLength;
      if (this.size <= 134217728 && fs.writeSync(this.file.fd, bytes.buffer) === bytes.byteLength) {
        return true;
      }
    } catch {}
    this.finish('写入失败，文件限制为 128 MiB');
    return false;
  }
  result(): string { return this.status; }
  private finish(message: string): void {
    if (this.file !== undefined) {
      try { fs.closeSync(this.file); } catch {}
      this.file = undefined;
    }
    try { fs.unlinkSync(this.path); } catch {}
    this.status = message;
    this.active = false;
  }
  async save(ctx: common.UIAbilityContext, name: string, alarm: boolean): Promise<void> {
    const f = this.file;
    if (f === undefined) { return; }
    this.file = undefined;
    try {
      fs.closeSync(f);
      if (alarm) {
        if (!ringtone.getSupportedRingtoneTypes().includes(ringtone.RingtoneType.ALARM)) {
          this.finish('设备不支持闹钟，请导出文件后手动选择');
          return;
        }
        const type = await ringtone.startRingtoneSetting(ctx, this.path, name);
        this.finish(type === ringtone.RingtoneType.ALARM ? '已设置闹钟铃声' : '已完成系统铃声设置');
        return;
      }
      const opt = new picker.DocumentSaveOptions();
      opt.newFileNames = [name];
      const out = await new picker.DocumentViewPicker(ctx).save(opt);
      if (!out.length) { this.finish('已取消'); return; }
      const dst = fs.openSync(out[0], fs.OpenMode.WRITE_ONLY | fs.OpenMode.TRUNC);
      try { fs.copyFileSync(this.path, dst.fd); } finally { fs.closeSync(dst); }
      this.finish('已保存音频');
    } catch {
      this.finish(alarm ? '已取消或设备不支持该格式，请尝试导出后手动选择' : '已取消或无法保存音频');
    }
  }
}
class KitExport {
  private output: AudioOut = new AudioOut();
  beginAudio(): boolean { return this.output.begin(this.context.cacheDir + '/looplet-export.wav'); }
  writeAudio(data: string): boolean { return this.output.append(data); }
  endAudio(name: string, alarm: boolean): void { this.output.save(this.context, name, alarm); }
  audioStatus(): string { return this.output.result(); }

  private context: common.UIAbilityContext;
  constructor(context: common.UIAbilityContext) {
    this.context = context;
  }
  syncInfo(): string {
    try {
      return fs.readTextSync(this.context.getApplicationContext().filesDir + '/shiduan-sync.json');
    } catch {
      return '';
    }
  }
  syncChunk(offset: number, count: number): string {
    if (offset < 0 || count < 1 || count > 131072) { return ''; }
    const f = fs.openSync(this.context.getApplicationContext().filesDir + '/shiduan-sync.bin', fs.OpenMode.READ_ONLY);
    try {
      const data = new ArrayBuffer(count);
      const n = fs.readSync(f.fd, data, { offset: offset, length: count });
      if (n !== count) { return ''; }
      return new util.Base64Helper().encodeToStringSync(new Uint8Array(data));
    } finally {
      fs.closeSync(f);
    }
  }
  syncReport(message: string): void {
    if (message.startsWith('verified ')) {
      const root = this.context.getApplicationContext().filesDir;
      try {
        fs.unlinkSync(root + '/shiduan-sync.json');
        fs.unlinkSync(root + '/shiduan-sync.bin');
        if (fs.accessSync(root + '/shiduan-probe.json')) {
          fs.unlinkSync(root + '/shiduan-probe.json');
        }
      } catch {
        console.warn('Temporary sync files could not be cleared');
      }
    }
    const f = fs.openSync(this.context.filesDir + '/shiduan-report.txt', fs.OpenMode.WRITE_ONLY | fs.OpenMode.CREATE | fs.OpenMode.TRUNC);
    try {
      fs.writeSync(f.fd, message.slice(0, 256));
    } finally { fs.closeSync(f); }
  }

  async saveKit(): Promise<void> {
    try {
      const options = new picker.DocumentSaveOptions();
      options.newFileNames = ['Looplet-Agent.zip'];
      const dialog = new picker.DocumentViewPicker(this.context);
      const uris = await dialog.save(options);
      if (uris.length === 0) { return; }
      const bytes = await this.context.resourceManager.getRawFileContent('Looplet-Agent.zip');
      const f = fs.openSync(uris[0], fs.OpenMode.WRITE_ONLY | fs.OpenMode.TRUNC);
      try {
        fs.writeSync(f.fd, bytes.buffer);
      } finally {
        fs.closeSync(f);
      }
    } catch (err) {
      console.error('Unable to save kit');
    }
  }
}

@Entry
@Component
struct Index {
  private controller: webview.WebviewController = new webview.WebviewController();

  private async choose(result: FileSelectorResult): Promise<void> {
    let selection: string[] = [];
    try {
      const context = this.getUIContext().getHostContext() as common.UIAbilityContext;
      const dialog = new picker.DocumentViewPicker(context);
      const options = new picker.DocumentSelectOptions();
      options.maxSelectNumber = 20;
      options.fileSuffixFilters = ['音频、字幕、封面和音乐包|.jpg,.jpeg,.png,.zip,.lrc,.m4a,.mp3,.aac,.wav,.flac,.ogg'];
      selection = await dialog.select(options);
    } catch {
      selection = [];
    }
    result.handleFileList(selection);
  }

  build() {
    Column() {
      Web({ src: $rawfile('index.html'), controller: this.controller })
        .javaScriptAccess(true)
        .javaScriptProxy({ object: new KitExport(this.getUIContext().getHostContext() as common.UIAbilityContext), name: 'ShiduanKit', methodList: ['saveKit','beginAudio','writeAudio','endAudio','audioStatus','syncInfo','syncChunk','syncReport'], controller: this.controller })
        .domStorageAccess(true)
        .mediaPlayGestureAccess(false)
        .onPermissionRequest((event: OnPermissionRequestEvent) => {
          const req = event.request;
          const list = req.getAccessibleResource();
          if (list.length !== 1 || list[0] !== 'TYPE_AUDIO_CAPTURE') {
            req.deny();
            return;
          }
          const ctx = this.getUIContext().getHostContext() as common.UIAbilityContext;
          abilityAccessCtrl.createAtManager().requestPermissionsFromUser(ctx, ['ohos.permission.MICROPHONE'])
            .then((result) => {
              if (result.authResults[0] === 0) { req.grant(list); } else { req.deny(); }
            }).catch(() => { req.deny(); });
        })
        .onShowFileSelector((event) => {
          if (!event) {
            return false;
          }
          this.choose(event.result);
          return true;
        })
        .width('100%')
        .height('100%')
    }.width('100%').height('100%').backgroundColor('#0c1420')
  }
}



