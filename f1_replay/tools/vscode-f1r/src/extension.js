'use strict';

const crypto = require('node:crypto');
const path = require('node:path');
const vscode = require('vscode');

const { readF1R, F1RViewError } = require('./f1rReader');
const { renderResult, renderError } = require('./render');

const VIEW_TYPE = 'f1r.preview';

/** Read-only preview: the file is never written, so it cannot be corrupted from here. */
class F1RPreviewProvider {
  openCustomDocument(uri) {
    return { uri, dispose() {} };
  }

  async resolveCustomEditor(document, panel) {
    const { webview } = panel;
    webview.options = { enableScripts: true, localResourceRoots: [] };

    const render = async () => {
      const opts = { nonce: crypto.randomBytes(16).toString('base64'), cspSource: webview.cspSource };
      try {
        const bytes = await vscode.workspace.fs.readFile(document.uri);
        webview.html = renderResult(readF1R(Buffer.from(bytes)), opts);
      } catch (err) {
        const message = err instanceof F1RViewError ? err.message : `Could not read the file: ${err.message}`;
        webview.html = renderError(message, opts);
      }
    };

    const subscriptions = [
      webview.onDidReceiveMessage((message) => {
        if (message && message.action === 'openAsText') {
          vscode.commands.executeCommand('vscode.openWith', document.uri, 'default');
        } else if (message && message.action === 'reload') {
          render();
        }
      }),
    ];
    if (document.uri.scheme === 'file') {
      const folder = vscode.Uri.file(path.dirname(document.uri.fsPath));
      const watcher = vscode.workspace.createFileSystemWatcher(
        new vscode.RelativePattern(folder, path.basename(document.uri.fsPath)),
      );
      watcher.onDidChange(render);
      watcher.onDidCreate(render);
      subscriptions.push(watcher);
    }
    panel.onDidDispose(() => subscriptions.forEach((s) => s.dispose()));
    await render();
  }
}

function activate(context) {
  context.subscriptions.push(
    vscode.window.registerCustomEditorProvider(VIEW_TYPE, new F1RPreviewProvider(), {
      supportsMultipleEditorsPerDocument: true,
    }),
  );
}

function deactivate() {}

module.exports = { activate, deactivate };
