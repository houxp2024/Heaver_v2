(function () {
  const messagesEl = document.getElementById("messages");
  const inputEl = document.getElementById("input");
  const sendBtn = document.getElementById("send");
  const statusEl = document.getElementById("status");
  const newChatBtn = document.getElementById("newChatBtn");
  const threadListEl = document.getElementById("threadList");
  const sidebarToggle = document.getElementById("sidebarToggle");
  const sidebar = document.getElementById("sidebar");

  const API_BASE = "";

  // ── thread_id 管理 ──
  function generateThreadId() {
    if (typeof crypto !== "undefined" && crypto.randomUUID) {
      return crypto.randomUUID();
    }
    return "xxxxxxxx-xxxx-4xxx-yxxx-xxxxxxxxxxxx".replace(/[xy]/g, function (c) {
      var r = (Math.random() * 16) | 0;
      var v = c === "x" ? r : (r & 0x3) | 0x8;
      return v.toString(16);
    });
  }

  var currentThreadId = generateThreadId();
  var isNewThread = true; // 标记当前是否为未发送消息的新对话

  // ── 侧边栏 toggle ──
  sidebarToggle.addEventListener("click", function () {
    sidebar.classList.toggle("collapsed");
  });

  // ── 对话列表管理 ──
  function loadThreadList() {
    fetch(API_BASE + "/api/threads")
      .then(function (res) { return res.json(); })
      .then(function (data) {
        var threads = data.threads || [];
        renderThreadList(threads);
      })
      .catch(function (err) {
        console.error("加载对话列表失败:", err);
      });
  }

  function renderThreadList(threads) {
    if (threads.length === 0 && isNewThread) {
      threadListEl.innerHTML = '<p class="sidebar-empty">暂无对话</p>';
      return;
    }
    var html = "";
    threads.forEach(function (t) {
      var active = t.thread_id === currentThreadId ? " active" : "";
      html += '<div class="thread-item' + active + '" data-thread-id="' + t.thread_id + '">' +
        '<span class="thread-item-title">' + escapeHtml(t.title) + '</span>' +
        '<button class="thread-item-delete" data-thread-id="' + t.thread_id + '" title="删除对话">&times;</button>' +
        '</div>';
    });
    threadListEl.innerHTML = html;

    // 绑定点击切换
    threadListEl.querySelectorAll(".thread-item").forEach(function (el) {
      el.addEventListener("click", function (e) {
        if (e.target.classList.contains("thread-item-delete")) return;
        var tid = this.getAttribute("data-thread-id");
        switchThread(tid);
      });
    });

    // 绑定删除
    threadListEl.querySelectorAll(".thread-item-delete").forEach(function (btn) {
      btn.addEventListener("click", function (e) {
        e.stopPropagation();
        var tid = this.getAttribute("data-thread-id");
        deleteThread(tid);
      });
    });
  }

  function escapeHtml(text) {
    var div = document.createElement("div");
    div.appendChild(document.createTextNode(text));
    return div.innerHTML;
  }

  function switchThread(threadId) {
    currentThreadId = threadId;
    isNewThread = false;
    // 加载该 thread 的消息
    messagesEl.innerHTML = '<p class="empty-hint">加载中...</p>';
    fetch(API_BASE + "/api/threads/" + encodeURIComponent(threadId) + "/messages")
      .then(function (res) { return res.json(); })
      .then(function (data) {
        var messages = data.messages || [];
        messagesEl.innerHTML = "";
        if (messages.length === 0) {
          messagesEl.innerHTML = '<p class="empty-hint">在下方输入消息开始对话（流式输出）</p>';
        } else {
          messages.forEach(function (m) {
            appendMessage(m.role, m.content);
          });
        }
        // 更新侧边栏高亮
        threadListEl.querySelectorAll(".thread-item").forEach(function (el) {
          el.classList.toggle("active", el.getAttribute("data-thread-id") === threadId);
        });
        setStatus("", false);
        sendBtn.disabled = false;
      })
      .catch(function (err) {
        messagesEl.innerHTML = '<p class="empty-hint">加载失败</p>';
        console.error("加载对话失败:", err);
      });
  }

  function deleteThread(threadId) {
    if (!confirm("确定要删除这个对话吗？")) return;
    fetch(API_BASE + "/api/threads/" + encodeURIComponent(threadId), {
      method: "DELETE"
    })
      .then(function (res) { return res.json(); })
      .then(function (data) {
        if (data.success) {
          // 如果删除的是当前对话，新建一个
          if (threadId === currentThreadId) {
            newChat();
          }
          loadThreadList();
        }
      })
      .catch(function (err) {
        console.error("删除对话失败:", err);
      });
  }

  function newChat() {
    currentThreadId = generateThreadId();
    isNewThread = true;
    messagesEl.innerHTML = '<p class="empty-hint">在下方输入消息开始对话（流式输出）</p>';
    setStatus("", false);
    inputEl.value = "";
    inputEl.focus();
    sendBtn.disabled = false;
    // 取消侧边栏高亮
    threadListEl.querySelectorAll(".thread-item").forEach(function (el) {
      el.classList.remove("active");
    });
  }

  newChatBtn.addEventListener("click", newChat);

  function setStatus(text, isError) {
    statusEl.textContent = text;
    statusEl.className = "status" + (isError ? " error" : "");
  }

  function appendMessage(role, content, toolCalls) {
    const hint = messagesEl.querySelector(".empty-hint");
    if (hint) hint.remove();
    const div = document.createElement("div");
    div.className = "msg " + role;
    const text = document.createTextNode(content || "");
    div.appendChild(text);
    if (toolCalls && toolCalls.length) {
      const toolDiv = document.createElement("div");
      toolDiv.className = "tool-call";
      toolDiv.textContent = "🔧 " + toolCalls.map(function (t) { return t.name + "(" + JSON.stringify(t.args) + ")"; }).join(" ");
      div.appendChild(toolDiv);
    }
    messagesEl.appendChild(div);
    messagesEl.scrollTop = messagesEl.scrollHeight;
  }

  function appendAssistantChunk(chunk) {
    let last = messagesEl.querySelector(".msg.assistant:last-child");
    if (!last || last.dataset.streaming !== "1") {
      last = document.createElement("div");
      last.className = "msg assistant";
      last.dataset.streaming = "1";
      messagesEl.appendChild(last);
      last.appendChild(document.createTextNode(""));
    }
    const textNode = last.childNodes[0];
    if (textNode) textNode.textContent = (textNode.textContent || "") + chunk;
    messagesEl.scrollTop = messagesEl.scrollHeight;
  }

  function finishAssistantMessage() {
    const last = messagesEl.querySelector(".msg.assistant:last-child");
    if (last) last.removeAttribute("data-streaming");
  }

  function getHistory() {
    const items = messagesEl.querySelectorAll(".msg");
    const history = [];
    items.forEach(function (el) {
      const role = el.classList.contains("user") ? "user" : "assistant";
      const content = (el.textContent || "").trim();
      if (content) history.push({ role: role, content: content });
    });
    return history;
  }

  function sendMessage() {
    const raw = (inputEl.value || "").trim();
    if (!raw) return;
    inputEl.value = "";
    sendBtn.disabled = true;
    setStatus("正在回复…", false);

    appendMessage("user", raw);
    var history = getHistory();
    history.pop();

    fetch(API_BASE + "/api/chat/stream", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ message: raw, history: history, thread_id: currentThreadId }),
    })
      .then(function (res) {
        if (!res.ok) throw new Error(res.statusText);
        return res.body.getReader();
      })
      .then(function (reader) {
        var decoder = new TextDecoder();
        var buffer = "";
        function read() {
          return reader.read().then(function (result) {
            if (result.done) {
              finishAssistantMessage();
              setStatus("", false);
              sendBtn.disabled = false;
              return;
            }
            buffer += decoder.decode(result.value, { stream: true });
            var lines = buffer.split("\n\n");
            buffer = lines.pop();
            lines.forEach(function (line) {
              if (line.startsWith("data: ")) {
                try {
                  var data = JSON.parse(line.slice(6));
                  if (data.type === "delta" && data.content) appendAssistantChunk(data.content);
                  if (data.type === "error") {
                    setStatus("错误: " + (data.message || "未知"), true);
                    finishAssistantMessage();
                  }
                  if (data.type === "done") {
                    finishAssistantMessage();
                    setStatus("", false);
                    sendBtn.disabled = false;
                    isNewThread = false;
                    loadThreadList(); // 刷新侧边栏对话列表
                  }
                } catch (e) {}
              }
            });
            return read();
          });
        }
        return read();
      })
      .catch(function (err) {
        setStatus("请求失败: " + (err.message || "未知"), true);
        finishAssistantMessage();
        sendBtn.disabled = false;
      });
  }

  sendBtn.addEventListener("click", sendMessage);
  inputEl.addEventListener("keydown", function (e) {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      sendMessage();
    }
  });

  // ========================================
  // MCP 配置管理
  // ========================================
  var configBtn = document.getElementById("configBtn");
  var configModal = document.getElementById("configModal");
  var closeModal = document.getElementById("closeModal");
  var cancelConfig = document.getElementById("cancelConfig");
  var saveConfig = document.getElementById("saveConfig");
  var addServerBtn = document.getElementById("addServerBtn");
  var serverListEl = document.getElementById("serverList");

  var servers = [];

  function openModal() {
    loadConfig();
    configModal.classList.add("show");
  }

  function closeModalFn() {
    configModal.classList.remove("show");
  }

  function loadConfig() {
    fetch(API_BASE + "/api/mcp-config")
      .then(function (res) { return res.json(); })
      .then(function (data) {
        servers = data.servers || [];
        renderServerList();
      })
      .catch(function (err) {
        console.error("加载配置失败:", err);
        servers = [];
        renderServerList();
      });
  }

  function renderServerList() {
    serverListEl.innerHTML = "";
    servers.forEach(function (server, index) {
      var item = document.createElement("div");
      item.className = "server-item";
      item.innerHTML = 
        '<div class="server-item-header">' +
          '<h3>服务器 #' + (index + 1) + '</h3>' +
          '<button type="button" class="delete-btn" data-index="' + index + '">&times;</button>' +
        '</div>' +
        '<div class="form-row">' +
          '<label>服务器名称</label>' +
          '<input type="text" data-field="server_name" value="' + (server.server_name || "") + '" placeholder="如: weather">' +
        '</div>' +
        '<div class="form-row">' +
          '<label>传输类型</label>' +
          '<select data-field="transport_type">' +
            '<option value="streamable-http"' + (server.transport_type === "streamable-http" ? " selected" : "") + '>streamable-http</option>' +
            '<option value="sse"' + (server.transport_type === "sse" ? " selected" : "") + '>sse</option>' +
            '<option value="stdio"' + (server.transport_type === "stdio" ? " selected" : "") + '>stdio</option>' +
          '</select>' +
        '</div>' +
        '<div class="form-row">' +
          '<label>服务器地址</label>' +
          '<input type="text" data-field="url" value="' + (server.url || "") + '" placeholder="如: http://localhost:8001/mcp">' +
        '</div>' +
        '<div class="form-row">' +
          '<label>SKILL.md 路径（可选）</label>' +
          '<input type="text" data-field="skill_md_path" value="' + (server.skill_md_path || "") + '" placeholder="如: mcp_skills/weather/SKILL.md">' +
        '</div>';
      serverListEl.appendChild(item);
    });

    // 绑定删除按钮事件
    serverListEl.querySelectorAll(".delete-btn").forEach(function (btn) {
      btn.addEventListener("click", function () {
        var idx = parseInt(this.getAttribute("data-index"), 10);
        servers.splice(idx, 1);
        renderServerList();
      });
    });

    // 绑定输入变化事件
    serverListEl.querySelectorAll("input, select").forEach(function (input) {
      input.addEventListener("change", function () {
        var item = this.closest(".server-item");
        var idx = Array.prototype.indexOf.call(serverListEl.children, item);
        var field = this.getAttribute("data-field");
        if (idx >= 0 && field) {
          servers[idx][field] = this.value;
        }
      });
    });
  }

  function addServer() {
    servers.push({
      server_name: "",
      transport_type: "streamable-http",
      url: "",
      skill_md_path: ""
    });
    renderServerList();
  }

  function saveConfigFn() {
    // 过滤掉空配置
    var validServers = servers.filter(function (s) {
      return s.server_name && s.url;
    });

    fetch(API_BASE + "/api/mcp-config", {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ servers: validServers })
    })
      .then(function (res) { return res.json(); })
      .then(function (data) {
        if (data.success) {
          closeModalFn();
          setStatus("MCP 配置已保存", false);
        } else {
          setStatus("保存失败", true);
        }
      })
      .catch(function (err) {
        setStatus("保存失败: " + err.message, true);
      });
  }

  configBtn.addEventListener("click", openModal);
  closeModal.addEventListener("click", closeModalFn);
  cancelConfig.addEventListener("click", closeModalFn);
  saveConfig.addEventListener("click", saveConfigFn);
  addServerBtn.addEventListener("click", addServer);

  // 点击模态框外部关闭
  configModal.addEventListener("click", function (e) {
    if (e.target === configModal) {
      closeModalFn();
    }
  });

  // ========================================
  // Workspace 工作区文件管理
  // ========================================
  var workspaceBtn = document.getElementById("workspaceBtn");
  var workspaceModal = document.getElementById("workspaceModal");
  var closeWorkspaceModal = document.getElementById("closeWorkspaceModal");
  var closeWorkspace = document.getElementById("closeWorkspace");
  var uploadFileBtn = document.getElementById("uploadFileBtn");
  var createDirBtn = document.getElementById("createDirBtn");
  var fileInput = document.getElementById("fileInput");
  var workspaceFileList = document.getElementById("workspaceFileList");
  var workspaceBreadcrumb = document.getElementById("workspaceBreadcrumb");
  var workspaceInfo = document.getElementById("workspaceInfo");

  var currentPath = "";

  function openWorkspaceModal() {
    workspaceModal.classList.add("show");
    loadWorkspaceFiles();
    loadWorkspaceInfo();
  }

  function closeWorkspaceModalFn() {
    workspaceModal.classList.remove("show");
  }

  function loadWorkspaceInfo() {
    fetch(API_BASE + "/api/workspace/info")
      .then(function (res) { return res.json(); })
      .then(function (data) {
        var sizeStr = formatFileSize(data.total_size);
        workspaceInfo.textContent = "文件: " + data.file_count + " | 大小: " + sizeStr;
      })
      .catch(function (err) {
        console.error("加载 workspace 信息失败:", err);
      });
  }

  function formatFileSize(bytes) {
    if (bytes === 0) return "0 B";
    var k = 1024;
    var sizes = ["B", "KB", "MB", "GB"];
    var i = Math.floor(Math.log(bytes) / Math.log(k));
    return parseFloat((bytes / Math.pow(k, i)).toFixed(2)) + " " + sizes[i];
  }

  function formatDate(timestamp) {
    var date = new Date(timestamp * 1000);
    return date.toLocaleString("zh-CN");
  }

  function loadWorkspaceFiles() {
    workspaceFileList.innerHTML = '<p class="loading">加载中...</p>';
    
    var url = API_BASE + "/api/workspace/files";
    if (currentPath) {
      url += "?path=" + encodeURIComponent(currentPath);
    }

    fetch(url)
      .then(function (res) {
        if (!res.ok) throw new Error("加载失败");
        return res.json();
      })
      .then(function (data) {
        renderBreadcrumb();
        if (data.type === "file") {
          renderFileDetail(data);
        } else {
          renderFileList(data.items);
        }
      })
      .catch(function (err) {
        workspaceFileList.innerHTML = '<p class="error">加载失败: ' + err.message + '</p>';
      });
  }

  function renderBreadcrumb() {
    var parts = currentPath ? currentPath.split("/").filter(Boolean) : [];
    var html = '<span class="breadcrumb-root" data-path="">工作区</span>';
    var pathSoFar = "";
    
    parts.forEach(function (part, index) {
      pathSoFar = pathSoFar ? pathSoFar + "/" + part : part;
      html += ' / <span class="breadcrumb-item" data-path="' + pathSoFar + '">' + part + '</span>';
    });
    
    workspaceBreadcrumb.innerHTML = html;
    
    // 绑定点击事件
    workspaceBreadcrumb.querySelectorAll("[data-path]").forEach(function (el) {
      el.addEventListener("click", function () {
        currentPath = this.getAttribute("data-path");
        loadWorkspaceFiles();
      });
    });
  }

  function renderFileList(items) {
    if (items.length === 0) {
      workspaceFileList.innerHTML = '<p class="empty">文件夹为空</p>';
      return;
    }

    var html = '<table class="file-table"><thead><tr>' +
      '<th>名称</th><th>类型</th><th>大小</th><th>修改时间</th><th>操作</th>' +
      '</tr></thead><tbody>';

    items.forEach(function (item) {
      var icon = item.type === "directory" ? "📁" : "📄";
      var size = item.size !== null ? formatFileSize(item.size) : "-";
      var date = formatDate(item.modified);
      
      html += '<tr>' +
        '<td class="file-name">' + icon + ' <span class="file-link" data-path="' + item.path + '" data-type="' + item.type + '">' + item.name + '</span></td>' +
        '<td>' + (item.type === "directory" ? "文件夹" : "文件") + '</td>' +
        '<td>' + size + '</td>' +
        '<td>' + date + '</td>' +
        '<td class="file-actions">' +
          '<button class="btn-small" data-action="download" data-path="' + item.path + '">' + (item.type === "directory" ? "下载 zip" : "下载") + '</button> ' +
          '<button class="btn-small btn-danger" data-action="delete" data-path="' + item.path + '">删除</button>' +
        '</td>' +
        '</tr>';
    });

    html += '</tbody></table>';
    workspaceFileList.innerHTML = html;

    // 绑定事件
    workspaceFileList.querySelectorAll(".file-link").forEach(function (el) {
      el.addEventListener("click", function () {
        var path = this.getAttribute("data-path");
        var type = this.getAttribute("data-type");
        if (type === "directory") {
          currentPath = path;
          loadWorkspaceFiles();
        }
      });
    });

    workspaceFileList.querySelectorAll("[data-action]").forEach(function (el) {
      el.addEventListener("click", function () {
        var action = this.getAttribute("data-action");
        var path = this.getAttribute("data-path");
        if (action === "download") {
          downloadFile(path);
        } else if (action === "delete") {
          deleteFile(path);
        }
      });
    });
  }

  function renderFileDetail(file) {
    workspaceFileList.innerHTML = 
      '<div class="file-detail">' +
      '<h3>📄 ' + file.name + '</h3>' +
      '<p>大小: ' + formatFileSize(file.size) + '</p>' +
      '<p>修改时间: ' + formatDate(file.modified) + '</p>' +
      '<button class="btn-primary" id="downloadCurrent">下载</button>' +
      ' <button class="btn-secondary" id="backToList">返回</button>' +
      '</div>';

    document.getElementById("downloadCurrent").addEventListener("click", function () {
      downloadFile(file.path);
    });
    document.getElementById("backToList").addEventListener("click", function () {
      currentPath = currentPath.split("/").slice(0, -1).join("/");
      loadWorkspaceFiles();
    });
  }

  function downloadFile(path) {
    var url = API_BASE + "/api/workspace/download?path=" + encodeURIComponent(path);
    var a = document.createElement("a");
    a.href = url;
    a.download = path.split("/").pop();
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
  }

  function deleteFile(path) {
    if (!confirm('确定要删除 "' + path.split("/").pop() + '" 吗？')) return;

    fetch(API_BASE + "/api/workspace/files?path=" + encodeURIComponent(path), {
      method: "DELETE"
    })
      .then(function (res) { return res.json(); })
      .then(function (data) {
        if (data.success) {
          loadWorkspaceFiles();
          loadWorkspaceInfo();
        }
      })
      .catch(function (err) {
        alert("删除失败: " + err.message);
      });
  }

  function uploadFile() {
    fileInput.click();
  }

  function handleFileSelect(e) {
    var file = e.target.files[0];
    if (!file) return;

    var formData = new FormData();
    formData.append("path", currentPath);
    formData.append("file", file);

    fetch(API_BASE + "/api/workspace/files", {
      method: "POST",
      body: formData
    })
      .then(function (res) { return res.json(); })
      .then(function (data) {
        if (data.success) {
          loadWorkspaceFiles();
          loadWorkspaceInfo();
        }
        fileInput.value = "";
      })
      .catch(function (err) {
        alert("上传失败: " + err.message);
        fileInput.value = "";
      });
  }

  function createDirectory() {
    var name = prompt("请输入文件夹名称:");
    if (!name) return;

    var path = currentPath ? currentPath + "/" + name : name;
    var formData = new FormData();
    formData.append("path", path);

    fetch(API_BASE + "/api/workspace/dirs", {
      method: "POST",
      body: formData
    })
      .then(function (res) { return res.json(); })
      .then(function (data) {
        if (data.success) {
          loadWorkspaceFiles();
        }
      })
      .catch(function (err) {
        alert("创建失败: " + err.message);
      });
  }

  workspaceBtn.addEventListener("click", openWorkspaceModal);
  closeWorkspaceModal.addEventListener("click", closeWorkspaceModalFn);
  closeWorkspace.addEventListener("click", closeWorkspaceModalFn);
  uploadFileBtn.addEventListener("click", uploadFile);
  createDirBtn.addEventListener("click", createDirectory);
  fileInput.addEventListener("change", handleFileSelect);

  // 点击模态框外部关闭
  workspaceModal.addEventListener("click", function (e) {
    if (e.target === workspaceModal) {
      closeWorkspaceModalFn();
    }
  });

  // ── 页面加载时初始化对话列表 ──
  loadThreadList();
})();
