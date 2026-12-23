// Bridges the YouTube page to the local helper (host/host.py), one helper process per clip.
const HOST = "com.youtube_clipper.host";

chrome.action.onClicked.addListener((tab) => {
  chrome.tabs.sendMessage(tab.id, { type: "toggle" }).catch(() => {}); // not a YouTube tab
});

chrome.runtime.onConnect.addListener((page) => {
  let pageOpen = true;
  page.onDisconnect.addListener(() => { pageOpen = false; });
  const reply = (msg) => { if (pageOpen) page.postMessage(msg); };

  page.onMessage.addListener((clip) => {
    // The helper outlives the page's port, so closing the tab doesn't lose the clip.
    const native = chrome.runtime.connectNative(HOST);
    let finished = false;
    native.onMessage.addListener((msg) => {
      if (msg.type !== "progress") finished = true;
      reply(msg);
      if (finished) native.disconnect();
    });
    native.onDisconnect.addListener(() => {
      const reason = chrome.runtime.lastError?.message || "";
      if (finished) return;
      reply({
        type: "error",
        message: /not found|forbidden/i.test(reason)
          ? "Local helper isn't installed. Run install.py, then try again."
          : `Local helper stopped unexpectedly. ${reason}`,
      });
    });
    native.postMessage(clip);
  });
});
