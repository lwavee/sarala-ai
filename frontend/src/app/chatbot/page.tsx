"use client";

import { Suspense, useState, useRef, useEffect, useCallback } from "react";
import { useSearchParams } from "next/navigation";
import { 
  Send, Mic, MicOff, Sparkles, Video, 
  Volume2, VolumeX, Radio, RefreshCw, Square, Paperclip, X
} from "lucide-react";
import { getSavedMode, normalizeModeId, SaralaModeId } from "@/lib/modes";
import { useAuth } from "@/context/AuthContext";
import { MarkdownMessage } from "@/components/chat/MarkdownMessage";
import { ImageAttachment } from "@/components/chat/ImageAttachment";
import { FileAttachment } from "@/components/chat/FileAttachment";
import { MessageActions } from "@/components/chat/MessageActions";
import { BrowserAction, type BrowserActionRequest } from "@/components/chat/BrowserAction";
import { DesktopAction, type DesktopActionRequest } from "@/components/chat/DesktopAction";

export interface AttachmentItem {
  id?: string;
  name: string;
  size?: string;
  url?: string;
  isImage?: boolean;
  mimeType?: string;
}

export interface Message {
  id: string;
  role: "user" | "sarla";
  text: string;
  attachments?: AttachmentItem[];
  attachment?: AttachmentItem;
  isStreaming?: boolean;
  clientAction?: BrowserActionRequest | DesktopActionRequest;
}

function ChatbotContent() {
  const { user, session, profile } = useAuth();
  const searchParams = useSearchParams();
  const urlChatId = searchParams.get('id');

  const [messages, setMessages] = useState<Message[]>([
    { id: "1", role: "sarla", text: "Hello! I am your advanced Personal AI Assistant, powered by ultra-fast intelligence models. How can I help you today? ✨" }
  ]);
  const [chatId, setChatId] = useState<string>("");
  const [isBackendChat, setIsBackendChat] = useState<boolean>(false);
  const [input, setInput] = useState("");
  const [isRecording, setIsRecording] = useState(false);
  const [isLoading, setIsLoading] = useState(false);
  const [themeMode, setThemeMode] = useState<SaralaModeId>(() => getSavedMode());
  
  // Real Human Cloned & In-Memory Streaming Voice States
  const [isVoiceEnabled, setIsVoiceEnabled] = useState(true);
  const [isSpeaking, setIsSpeaking] = useState(false);
  const [isVoiceLoading, setIsVoiceLoading] = useState(false);
  const [speakingMessageId, setSpeakingMessageId] = useState<string | null>(null);

  // Message inline edit state
  const [editingMessageId, setEditingMessageId] = useState<string | null>(null);
  const [editText, setEditText] = useState("");

  const recognitionRef = useRef<any>(null);
  const messagesEndRef = useRef<HTMLDivElement>(null);
  const audioPlayerRef = useRef<HTMLAudioElement | null>(null);
  const fileInputRef = useRef<HTMLInputElement>(null);
  const activeLoadingChatIdRef = useRef<string | null>(null);
  const [isUploadingFile, setIsUploadingFile] = useState(false);
  const [attachedFile, setAttachedFile] = useState<{ id: string; name: string; size: string; isImage: boolean; url?: string } | null>(null);

  const loadChatById = useCallback(async (id: string) => {
    if (!id) return;
    const targetId = String(id);
    activeLoadingChatIdRef.current = targetId;

    if (audioPlayerRef.current) {
      audioPlayerRef.current.pause();
      audioPlayerRef.current.currentTime = 0;
      audioPlayerRef.current = null;
    }
    if (typeof window !== "undefined" && "speechSynthesis" in window) {
      window.speechSynthesis.cancel();
    }
    setIsSpeaking(false);
    setIsVoiceLoading(false);
    setSpeakingMessageId(null);
    setEditingMessageId(null);

    setChatId(targetId);

    // 1. If authenticated, fetch messages from persistent backend API
    const apiUrl = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8008";
    const authToken = session?.access_token || session?.token || (typeof window !== "undefined" ? localStorage.getItem("sarla_auth_token") : null);
    if (authToken) {
      try {
        const res = await fetch(`${apiUrl}/api/conversations/${targetId}/messages`, {
          headers: {
            "Authorization": `Bearer ${authToken}`,
          },
        });
        if (activeLoadingChatIdRef.current !== targetId) return; // Stale response discarded
        if (res.ok) {
          setIsBackendChat(true);
          const json = await res.json();
          const fetchedMsgs = json.data || json.messages || [];
          if (Array.isArray(fetchedMsgs) && fetchedMsgs.length > 0) {
            const token = authToken;
            setMessages(
              fetchedMsgs.map((m: any, idx: number) => {
                const rawAttachments = m.metadata?.attachments || [];
                const parsedAttachments: AttachmentItem[] = rawAttachments.map((att: any) => {
                  const ext = (att.file_extension || att.original_name?.split('.').pop() || "").toLowerCase();
                  const isImg = ["jpg", "jpeg", "png", "webp", "gif"].includes(ext) || att.mime_type?.startsWith("image/");
                  const sizeFormatted = att.size_bytes
                    ? (att.size_bytes > 1024 * 1024 ? `${(att.size_bytes / (1024 * 1024)).toFixed(1)} MB` : `${(att.size_bytes / 1024).toFixed(1)} KB`)
                    : undefined;
                  const downloadUrl = att.id
                    ? `${apiUrl}/api/files/${att.id}/download${token ? `?token=${encodeURIComponent(token)}` : ""}`
                    : undefined;
                  return {
                    id: att.id,
                    name: att.original_name,
                    size: sizeFormatted,
                    isImage: isImg,
                    url: downloadUrl,
                    mimeType: att.mime_type,
                  };
                });

                const fallbackAtt = parsedAttachments[0] || (m.metadata?.attachment ? {
                  name: m.metadata.attachment.name || m.metadata.attachment.original_name,
                  size: m.metadata.attachment.size,
                  url: m.metadata.attachment.url,
                  isImage: m.metadata.attachment.isImage,
                } : undefined);

                return {
                  id: m.id || `${Date.now()}_${idx}`,
                  role: m.role === "assistant" ? "sarla" : (m.role === "sarla" ? "sarla" : "user"),
                  text: m.content || m.text || "",
                  attachments: parsedAttachments.length > 0 ? parsedAttachments : (fallbackAtt ? [fallbackAtt] : undefined),
                  attachment: fallbackAtt,
                };
              })
            );
            return;
          } else {
            setMessages([
              { id: "1", role: "sarla", text: "Namaste! Main Sarla AI hoon. Aaj naye topic par kya baatein karein? 😊" }
            ]);
            return;
          }
        }
      } catch (err) {
        console.debug("Backend messages load error, falling back to local storage:", err);
      }
    }

    // 2. Fallback to user-scoped localStorage for guest or offline mode
    try {
      const storageKey = user?.id ? `sarla_chat_history_${user.id}` : "sarla_guest_chat_history";
      const historyStr = localStorage.getItem(storageKey) || "[]";
      const history = JSON.parse(historyStr);
      const found = history.find((h: any) => String(h.id) === targetId);
      if (found && Array.isArray(found.messages) && found.messages.length > 0) {
        setIsBackendChat(false);
        setMessages(found.messages);
        return;
      }
    } catch (e) {
      console.error("Error loading chat history:", e);
    }

    // 3. Fallback: If chat was not found on backend or in local history,
    // gracefully reset to a clean state and strip the stale id from URL
    setIsBackendChat(false);
    const freshId = Date.now().toString();
    setChatId(freshId);
    if (typeof window !== "undefined") {
      window.history.replaceState({}, '', '/chatbot');
    }
    setMessages([
      { id: "1", role: "sarla", text: "Namaste! Main Sarla AI hoon. Aaj naye topic par kya baatein karein? 😊" }
    ]);
  }, [session?.access_token, user?.id]);

  useEffect(() => {
    if (typeof window !== "undefined") {
      const query = searchParams.get('q');
      if (query && !window.sessionStorage.getItem('query_handled')) {
        setInput(query);
        window.sessionStorage.setItem('query_handled', 'true');
        window.history.replaceState({}, '', '/chatbot');
      }
    }

    const activeMode = getSavedMode();
    setThemeMode(activeMode);

    const handleStorage = () => {
      setThemeMode(getSavedMode());
    };

    const handleNewChat = () => {
      stopSpeaking();
      const newId = Date.now().toString();
      setChatId(newId);
      setIsBackendChat(false);
      setMessages([
        { id: "1", role: "sarla", text: "Namaste! Main Sarla AI hoon. Aaj naye topic par kya baatein karein? 😊" }
      ]);
      setAttachedFile(null);
      setEditingMessageId(null);
      window.history.pushState({}, '', '/chatbot');
    };

    const handleOpenChat = (e: any) => {
      if (e.detail?.id) {
        loadChatById(e.detail.id);
      }
    };

    const handleThemeChange = (e: any) => {
      const mode = normalizeModeId(e.detail?.mode || getSavedMode());
      setThemeMode(mode);
    };

    const handleAuthUpdated = () => {
      if (!session?.access_token) {
        setChatId("");
        setMessages([
          { id: "1", role: "sarla", text: "Hello! I am your advanced Personal AI Assistant, powered by ultra-fast intelligence models. How can I help you today? ✨" }
        ]);
      }
    };

    window.addEventListener("storage", handleStorage);
    window.addEventListener("sarla_theme_changed", handleThemeChange);
    window.addEventListener("sarla_mode_changed", handleThemeChange);
    window.addEventListener("sarla_new_chat", handleNewChat);
    window.addEventListener("sarla_open_chat", handleOpenChat);
    window.addEventListener("sarla_auth_updated", handleAuthUpdated);

    return () => {
      window.removeEventListener("storage", handleStorage);
      window.removeEventListener("sarla_theme_changed", handleThemeChange);
      window.removeEventListener("sarla_mode_changed", handleThemeChange);
      window.removeEventListener("sarla_new_chat", handleNewChat);
      window.removeEventListener("sarla_open_chat", handleOpenChat);
      window.removeEventListener("sarla_auth_updated", handleAuthUpdated);
      stopSpeaking();
    };
  }, [searchParams, loadChatById, session?.access_token]);

  // Sync when URL query parameter ?id= changes
  useEffect(() => {
    if (urlChatId) {
      loadChatById(urlChatId);
    } else {
      if (!chatId) setChatId(Date.now().toString());
    }
  }, [urlChatId, loadChatById]);

  const saveToHistory = (id: string, msgs: Message[]) => {
    const firstUserMsg = msgs.find(m => m.role === "user");
    if (!firstUserMsg) return;
    
    const title = firstUserMsg.text.slice(0, 30) + (firstUserMsg.text.length > 30 ? "..." : "");
    const storageKey = user?.id ? `sarla_chat_history_${user.id}` : "sarla_guest_chat_history";
    const historyStr = localStorage.getItem(storageKey) || "[]";
    let history = [];
    try { history = JSON.parse(historyStr); } catch(e) {}
    
    const targetId = String(id || Date.now().toString());
    const existingIdx = history.findIndex((h: any) => String(h.id) === targetId);
    if (existingIdx >= 0) {
      history[existingIdx].messages = msgs;
      history[existingIdx].updatedAt = Date.now();
    } else {
      history.unshift({
        id: targetId,
        title,
        messages: msgs,
        createdAt: Date.now(),
        updatedAt: Date.now()
      });
    }
    localStorage.setItem(storageKey, JSON.stringify(history));
    window.dispatchEvent(new CustomEvent("sarla_history_updated"));
  };

  const scrollToBottom = () => {
    messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
  };

  useEffect(() => {
    scrollToBottom();
  }, [messages, isLoading, isSpeaking]);

  // Clean text for speech output (strip emojis, markdown, special formatting)
  const cleanTextForSpeech = (rawText: string) => {
    return rawText
      .replace(/[\u{1F600}-\u{1F64F}\u{1F300}-\u{1F5FF}\u{1F680}-\u{1F6FF}\u{1F900}-\u{1F9FF}\u{2600}-\u{26FF}\u{2700}-\u{27BF}]/gu, "")
      .replace(/```[a-zA-Z0-9_-]*\n([\s\S]*?)```/g, "")
      .replace(/\*\*(.*?)\*\*/g, "$1")
      .replace(/#(.*?)\n/g, "$1")
      .replace(/`(.*?)`/g, "$1")
      .replace(/[\\*_{}[\]()#+\-.!]/g, " ")
      .replace(/\s+/g, " ")
      .trim();
  };

  // Browser speech synthesis fallback
  const fallbackBrowserSpeech = (cleaned: string, msgId?: string) => {
    if (typeof window === "undefined" || !("speechSynthesis" in window)) {
      setIsSpeaking(false);
      setIsVoiceLoading(false);
      setSpeakingMessageId(null);
      return;
    }
    window.speechSynthesis.cancel();
    const utterance = new SpeechSynthesisUtterance(cleaned);
    const voices = window.speechSynthesis.getVoices().filter((voice) => voice.localService);
    const femaleVoice = voices.find(v => 
      v.name.includes("Swara") || 
      v.name.includes("Neerja") || 
      v.name.includes("Google हिन्दी") ||
      (v.name.includes("Female") && (v.lang.includes("hi") || v.lang.includes("en-IN"))) ||
      v.lang.includes("hi-IN") ||
      v.lang.includes("en-IN")
    ) || voices.find(v => v.name.includes("Female")) || voices[0];

    if (!femaleVoice) {
      setIsSpeaking(false);
      setIsVoiceLoading(false);
      setSpeakingMessageId(null);
      return;
    }
    utterance.voice = femaleVoice;
    utterance.pitch = 1.05;
    utterance.rate = 1.0;
    utterance.onstart = () => { setIsSpeaking(true); setIsVoiceLoading(false); if (msgId) setSpeakingMessageId(msgId); };
    utterance.onend = () => { setIsSpeaking(false); setIsVoiceLoading(false); setSpeakingMessageId(null); };
    utterance.onerror = () => { setIsSpeaking(false); setIsVoiceLoading(false); setSpeakingMessageId(null); };
    window.speechSynthesis.speak(utterance);
  };

  // In-Memory Streaming Voice Playback (Zero Disk Writes)
  const speakText = async (rawText: string, customAudioUrl?: string, msgId?: string) => {
    stopSpeaking();
    const cleaned = cleanTextForSpeech(rawText);
    if (!cleaned) return;

    setIsSpeaking(true);
    setIsVoiceLoading(true);
    if (msgId) setSpeakingMessageId(msgId);

    const apiUrl = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8008";
    const streamUrl = customAudioUrl 
      ? (customAudioUrl.startsWith("http") ? customAudioUrl : `${apiUrl}${customAudioUrl}`)
      : `${apiUrl}/voice/stream?text=${encodeURIComponent(cleaned)}&language=hi`;

    try {
      const audio = new Audio(streamUrl);
      audioPlayerRef.current = audio;

      audio.onplay = () => {
        setIsSpeaking(true);
        setIsVoiceLoading(false);
      };
      audio.onended = () => {
        setIsSpeaking(false);
        setIsVoiceLoading(false);
        setSpeakingMessageId(null);
      };
      audio.onerror = () => {
        console.warn("In-memory streaming audio error, switching to browser TTS fallback.");
        fallbackBrowserSpeech(cleaned, msgId);
      };

      await audio.play();
    } catch (err) {
      console.warn("Audio play failed, using fallback TTS:", err);
      fallbackBrowserSpeech(cleaned, msgId);
    }
  };

  const stopSpeaking = () => {
    if (audioPlayerRef.current) {
      audioPlayerRef.current.pause();
      audioPlayerRef.current.currentTime = 0;
      audioPlayerRef.current = null;
    }
    if (typeof window !== "undefined" && "speechSynthesis" in window) {
      window.speechSynthesis.cancel();
    }
    setIsSpeaking(false);
    setIsVoiceLoading(false);
    setSpeakingMessageId(null);
  };

  const toggleVoiceMode = () => {
    if (isVoiceEnabled) {
      stopSpeaking();
      setIsVoiceEnabled(false);
    } else {
      setIsVoiceEnabled(true);
    }
  };

  // Speech-to-Text (Microphone Input)
  const toggleRecording = () => {
    if (typeof window === "undefined") return;

    const SpeechRecognition = (window as any).SpeechRecognition || (window as any).webkitSpeechRecognition;
    if (!SpeechRecognition) {
      alert("Voice input is supported in Google Chrome, Microsoft Edge, and modern browsers.");
      return;
    }

    if (isRecording) {
      if (recognitionRef.current) {
        recognitionRef.current.stop();
      }
      setIsRecording(false);
      return;
    }

    try {
      const recognition = new SpeechRecognition();
      recognition.lang = "hi-IN";
      recognition.interimResults = true;
      recognition.maxAlternatives = 1;

      recognition.onstart = () => {
        setIsRecording(true);
        stopSpeaking();
      };

      recognition.onresult = (event: any) => {
        let transcript = "";
        for (let i = event.resultIndex; i < event.results.length; i++) {
          transcript += event.results[i][0].transcript;
        }
        setInput(transcript);
      };

      recognition.onerror = (event: any) => {
        console.error("Speech recognition error", event.error);
        setIsRecording(false);
      };

      recognition.onend = () => {
        setIsRecording(false);
      };

      recognitionRef.current = recognition;
      recognition.start();
    } catch (err) {
      console.error(err);
      setIsRecording(false);
    }
  };

  const handleFileUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;

    // Check token
    const token = session?.access_token || session?.token || (typeof window !== "undefined" ? localStorage.getItem("sarla_auth_token") : null);
    if (!token) {
      setMessages(prev => [...prev, {
        id: Date.now().toString(),
        role: "sarla",
        text: "🔒 Please log in first to securely upload and manage your files in Sarala AI."
      }]);
      if (fileInputRef.current) fileInputRef.current.value = "";
      return;
    }

    const sizeFormatted = file.size > 1024 * 1024
      ? `${(file.size / (1024 * 1024)).toFixed(2)} MB`
      : `${(file.size / 1024).toFixed(1)} KB`;

    setIsLoading(true);
    setIsUploadingFile(true);

    const formData = new FormData();
    formData.append("file", file);
    if (isBackendChat && chatId && isUuid(chatId)) {
      formData.append("conversation_id", chatId);
    }

    try {
      const apiUrl = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8008";
      let res = await fetch(`${apiUrl}/api/files`, {
        method: "POST",
        headers: {
          Authorization: `Bearer ${token}`,
        },
        body: formData,
      });

      let data = await res.json();

      // Auto-recovery: If backend rejected because conversation wasn't found or access was denied,
      // retry upload without conversation_id so file upload succeeds cleanly!
      if (!res.ok && res.status === 404 && (data.detail?.includes("Conversation not found") || data.message?.includes("Conversation not found"))) {
        const retryFormData = new FormData();
        retryFormData.append("file", file);
        setIsBackendChat(false);
        const freshId = Date.now().toString();
        setChatId(freshId);
        if (typeof window !== "undefined") {
          window.history.replaceState({}, '', '/chatbot');
        }
        res = await fetch(`${apiUrl}/api/files`, {
          method: "POST",
          headers: {
            Authorization: `Bearer ${token}`,
          },
          body: retryFormData,
        });
        data = await res.json();
      }

      if (res.ok && data.success) {
        const fileDoc = data.data || data.file;
        const ext = (fileDoc.file_extension || fileDoc.original_name?.split('.').pop() || "").toLowerCase();
        const isImg = ["jpg", "jpeg", "png", "webp"].includes(ext) || file.type.startsWith("image/");
        const isDoc = ["pdf", "txt", "md", "docx", "csv"].includes(ext);

        // Pre-process document if applicable
        if (isDoc && fileDoc.id) {
          try {
            await fetch(`${apiUrl}/api/files/${fileDoc.id}/process`, {
              method: "POST",
              headers: {
                Authorization: `Bearer ${token}`,
                "Content-Type": "application/json",
              },
            });
          } catch (pe) {
            console.error("Document processing call failed:", pe);
          }
        }

        // Create local object URL for instant image preview
        const localPreviewUrl = isImg ? URL.createObjectURL(file) : undefined;

        // Attach file to composer state
        setAttachedFile({
          id: fileDoc.id,
          name: fileDoc.original_name,
          size: sizeFormatted,
          isImage: isImg,
          url: localPreviewUrl,
        });
      } else {
        const errorDetail = data.detail || data.error || data.message || "Failed to upload file.";
        setMessages(prev => {
          const updated = [...prev, {
            id: Date.now().toString(),
            role: "sarla" as const,
            text: `❌ Upload failed: ${errorDetail}`,
          }];
          if (chatId) saveToHistory(chatId, updated);
          return updated;
        });
      }
    } catch (error) {
      setMessages(prev => {
        const updated = [...prev, {
          id: Date.now().toString(),
          role: "sarla" as const,
          text: "❌ Network error while uploading file. Please try again.",
        }];
        if (chatId) saveToHistory(chatId, updated);
        return updated;
      });
    } finally {
      setIsLoading(false);
      setIsUploadingFile(false);
      if (fileInputRef.current) fileInputRef.current.value = "";
    }
  };

  const isUuid = (val: string | null | undefined): boolean => {
    if (!val) return false;
    return /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i.test(val);
  };

  const executeSend = async (messageText: string, attachmentObj?: typeof attachedFile) => {
    if (!messageText.trim() && !attachmentObj) return;
    if (isLoading) return;

    const currentMode = getSavedMode();
    const authToken = session?.access_token || session?.token || (typeof window !== "undefined" ? localStorage.getItem("sarla_auth_token") : null);
    const isAuthenticated = Boolean(authToken);
    const conversationIdToSend = (isAuthenticated && isBackendChat && chatId && isUuid(chatId)) ? chatId : undefined;
    const userName = profile?.full_name || profile?.nickname || user?.email?.split('@')[0] || "";
    const userNickname = profile?.nickname || "";

    const userMessage: Message = { 
      id: Date.now().toString(), 
      role: "user", 
      text: messageText.trim() || (attachmentObj?.isImage ? "What is this?" : `Analyze this file: ${attachmentObj?.name}`),
      attachments: attachmentObj ? [{
        id: attachmentObj.id,
        name: attachmentObj.name,
        size: attachmentObj.size,
        isImage: attachmentObj.isImage,
        url: attachmentObj.url,
      }] : undefined,
      attachment: attachmentObj ? {
        id: attachmentObj.id,
        name: attachmentObj.name,
        size: attachmentObj.size,
        isImage: attachmentObj.isImage,
        url: attachmentObj.url,
      } : undefined,
    };

    const newMessages = [...messages, userMessage];
    setMessages(newMessages);
    setInput("");
    setAttachedFile(null);
    setIsLoading(true);
    stopSpeaking();
    if (chatId) {
      saveToHistory(chatId, newMessages);
    }

    const clientMsgId = `client_msg_${Date.now()}_${Math.random().toString(36).substring(2, 9)}`;

    try {
      const apiUrl = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8008";
      const headers: Record<string, string> = { "Content-Type": "application/json" };
      if (authToken) {
        headers["Authorization"] = `Bearer ${authToken}`;
      }

      let res = await fetch(`${apiUrl}/chat`, {
        method: "POST",
        headers,
        body: JSON.stringify({ 
          message: userMessage.text, 
          conversation_id: conversationIdToSend,
          client_message_id: clientMsgId,
          theme_mode: currentMode,
          user_name: userName,
          user_nickname: userNickname,
          attachment_ids: attachmentObj ? [attachmentObj.id] : undefined,
          task_type: attachmentObj?.isImage ? "vision" : undefined,
        })
      });

      let data = await res.json();

      // Auto-recovery 1: If rejected because authentication is required for conversation or attachments (401),
      // retry cleanly as an unauthenticated/guest prompt so the user's message is answered without error!
      if (!res.ok && res.status === 401 && (data.detail?.includes("Authentication required") || data.message?.includes("Authentication required"))) {
        setIsBackendChat(false);
        const retryRes = await fetch(`${apiUrl}/chat`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ 
            message: userMessage.text, 
            conversation_id: undefined,
            client_message_id: `${clientMsgId}_guest`,
            theme_mode: currentMode,
            user_name: userName,
            user_nickname: userNickname,
          })
        });
        if (retryRes.ok) {
          res = retryRes;
          data = await retryRes.json();
        }
      }

      // Auto-recovery 2: If conversation was deleted or not owned, retry creating a fresh conversation
      if (!res.ok && res.status === 404 && (data.detail?.includes("Conversation not found") || data.message?.includes("Conversation not found"))) {
        setIsBackendChat(false);
        const retryHeaders: Record<string, string> = { "Content-Type": "application/json" };
        if (authToken) retryHeaders["Authorization"] = `Bearer ${authToken}`;
        const retryRes = await fetch(`${apiUrl}/chat`, {
          method: "POST",
          headers: retryHeaders,
          body: JSON.stringify({ 
            message: userMessage.text, 
            conversation_id: undefined,
            client_message_id: `${clientMsgId}_retry`,
            theme_mode: currentMode,
            user_name: userName,
            user_nickname: userNickname,
            attachment_ids: attachmentObj ? [attachmentObj.id] : undefined,
            task_type: attachmentObj?.isImage ? "vision" : undefined,
          })
        });
        if (retryRes.ok) {
          res = retryRes;
          data = await retryRes.json();
        }
      }

      if (!res.ok) {
        const errorDetail = data.detail || data.message || "Request failed. Please try again.";
        const errMsg = typeof errorDetail === "string" ? errorDetail : "Maaf kijiye, message process karne mein error aaya.";
        const errMessage: Message = { 
          id: (Date.now() + 1).toString(), 
          role: "sarla", 
          text: `⚠️ ${errMsg}` 
        };
        const updatedMessages = [...newMessages, errMessage];
        setMessages(updatedMessages);
        if (chatId) saveToHistory(chatId, updatedMessages);
        return;
      }

      const responseText = data.response || "Sorry, koi error aa gaya.";
      const returnedConvId = data.conversation_id || chatId;

      if (returnedConvId) {
        setIsBackendChat(true);
        if (returnedConvId !== chatId) {
          setChatId(returnedConvId);
          window.history.replaceState({}, '', `/chatbot?id=${returnedConvId}`);
        }
      }
      
      const sarlaMsgId = (Date.now() + 1).toString();
      const sarlaMessage: Message = { 
        id: sarlaMsgId, 
        role: "sarla", 
        text: responseText,
        clientAction: data.client_action,
      };
      
      const updatedMessages = [...newMessages, sarlaMessage];
      setMessages(updatedMessages);
      if (returnedConvId) {
        saveToHistory(returnedConvId, updatedMessages);
      }

      // Play audio response via in-memory stream if voice enabled
      if (isVoiceEnabled) {
        if (data.server_voice_enabled === false) {
          stopSpeaking();
          const cleaned = cleanTextForSpeech(responseText);
          if (cleaned) fallbackBrowserSpeech(cleaned, sarlaMsgId);
        } else {
          speakText(responseText, data.audio_url, sarlaMsgId);
        }
      }
    } catch (error) {
      console.error(error);
      const errMsg = "Maaf kijiye, backend se connect nahi ho paya. Kripya thodi der baad dobara koshish karein.";
      setMessages(prev => [...prev, {
        id: Date.now().toString(),
        role: "sarla",
        text: errMsg
      }]);
      if (isVoiceEnabled) speakText(errMsg);
    } finally {
      setIsLoading(false);
    }
  };

  const handleSend = () => {
    executeSend(input, attachedFile || undefined);
  };

  const handleKeyDown = (e: React.KeyboardEvent) => {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      handleSend();
    }
  };

  const handleStartEdit = (msgId: string, currentText: string) => {
    setEditingMessageId(msgId);
    setEditText(currentText);
  };

  const handleCancelEdit = () => {
    setEditingMessageId(null);
    setEditText("");
  };

  const handleSaveEdit = (msgId: string) => {
    if (!editText.trim()) return;
    const targetMsg = messages.find(m => m.id === msgId);
    const targetAttachments = targetMsg?.attachments;
    setEditingMessageId(null);

    // Find message index and remove messages after it
    const msgIndex = messages.findIndex(m => m.id === msgId);
    if (msgIndex >= 0) {
      const priorMessages = messages.slice(0, msgIndex);
      setMessages(priorMessages);
    }

    const attObj = targetAttachments && targetAttachments[0] ? {
      id: targetAttachments[0].id || "",
      name: targetAttachments[0].name,
      size: targetAttachments[0].size || "",
      isImage: Boolean(targetAttachments[0].isImage),
      url: targetAttachments[0].url,
    } : undefined;

    executeSend(editText, attObj);
  };

  const getUserBubbleGradient = () => {
    switch (themeMode) {
      case "love":
        return "bg-gradient-to-r from-pink-500 via-rose-500 to-pink-600 text-white shadow-md shadow-pink-500/25";
      case "expert":
        return "bg-gradient-to-r from-cyan-600 via-blue-600 to-indigo-600 text-white shadow-md shadow-cyan-500/25";
      case "normal":
      default:
        return "bg-gradient-to-r from-indigo-600 to-purple-600 text-white shadow-md shadow-indigo-500/25";
    }
  };

  const getSendButtonGradient = () => {
    switch (themeMode) {
      case "love":
        return "bg-gradient-to-r from-pink-500 to-rose-600 hover:from-pink-600 hover:to-rose-700 shadow-pink-500/25";
      case "expert":
        return "bg-gradient-to-r from-cyan-500 to-blue-600 hover:from-cyan-600 hover:to-blue-700 shadow-cyan-500/25";
      case "normal":
      default:
        return "bg-gradient-to-r from-indigo-500 to-purple-600 hover:from-indigo-600 hover:to-purple-700 shadow-indigo-500/25";
    }
  };

  return (
    <div className="flex-1 flex flex-col h-full min-h-0 relative overflow-hidden p-2 sm:p-4 md:p-6 bg-transparent text-[var(--theme-text-primary)] font-sans">

      {/* Header */}
      <header className="glass-panel rounded-2xl p-2.5 sm:p-4 flex items-center justify-between mb-2 sm:mb-4 animate-fade-in z-10 relative shrink-0 shadow-sm">
        <div className="flex items-center gap-3 min-w-0">
          <div className={`w-8 h-8 sm:w-10 sm:h-10 rounded-xl ${getSendButtonGradient()} flex items-center justify-center shrink-0 shadow-md`}>
            <Sparkles size={16} className="text-white" />
          </div>
          <div className="truncate">
            <h2 className="text-sm sm:text-base md:text-lg font-bold text-[var(--theme-text-primary)] tracking-wide flex items-center gap-2 truncate">
              <span>Sarla AI</span>
              <span className="w-1.5 h-1.5 rounded-full bg-emerald-500 animate-pulse"></span>
            </h2>
            <div className="text-[10px] sm:text-xs text-[var(--theme-text-muted)] flex items-center gap-1 truncate font-medium">
              {isLoading ? (
                <span className="text-[var(--accent)] font-semibold flex items-center gap-1 animate-pulse">
                  <RefreshCw size={11} className="animate-spin" /> Sarla is thinking...
                </span>
              ) : isVoiceLoading ? (
                <span className="text-pink-500 font-semibold flex items-center gap-1 animate-pulse">
                  <Radio size={11} className="animate-spin" /> Sarla is preparing voice...
                </span>
              ) : isSpeaking ? (
                <span className="text-pink-500 font-semibold flex items-center gap-1 animate-pulse">
                  <span className="flex items-center gap-0.5 h-3">
                    <span className="w-0.5 bg-pink-500 animate-sound-wave-1 rounded"></span>
                    <span className="w-0.5 bg-pink-500 animate-sound-wave-2 rounded"></span>
                    <span className="w-0.5 bg-pink-500 animate-sound-wave-3 rounded"></span>
                  </span>
                  <span>Sarala is speaking...</span>
                </span>
              ) : (
                <span>Aapki AI Dost</span>
              )}
            </div>
          </div>
        </div>

        {/* Action Controls: Live Mode & Voice Toggle */}
        <div className="flex items-center gap-2 shrink-0">
          <button
            onClick={() => window.dispatchEvent(new CustomEvent("sarla_open_live"))}
            className="flex items-center gap-1.5 px-3 py-1.5 rounded-xl glass-button text-[var(--theme-text-primary)] text-xs font-semibold transition-all shadow-2xs cursor-pointer"
            title="Open Live Sarala"
            aria-label="Open Live Sarala"
          >
            <Video size={14} className="text-[var(--accent)]" />
            <span className="hidden sm:inline">Live Sarala</span>
            <span className="w-1.5 h-1.5 rounded-full bg-[var(--accent)] animate-pulse"></span>
          </button>

          <button
            onClick={toggleVoiceMode}
            className={`flex items-center gap-1.5 px-3 py-1.5 rounded-xl border text-xs font-semibold transition-all cursor-pointer shadow-2xs ${
              isVoiceEnabled 
                ? "bg-[var(--accent)]/15 border-[var(--accent)]/30 text-[var(--theme-text-primary)] hover:bg-[var(--accent)]/25" 
                : "glass-button text-[var(--theme-text-muted)] hover:text-[var(--theme-text-primary)]"
            }`}
            title={isVoiceEnabled ? "Mute Sarla's Voice Response" : "Enable Sarla's Streaming Voice"}
            aria-label={isVoiceEnabled ? "Mute voice response" : "Enable voice response"}
          >
            {isVoiceEnabled ? (
              <Volume2 size={14} className={isSpeaking ? "animate-pulse text-[var(--accent)]" : isVoiceLoading ? "animate-spin text-[var(--accent)]" : "text-[var(--accent)]"} />
            ) : (
              <VolumeX size={14} />
            )}
            <span className="hidden sm:inline text-[11px]">{isVoiceEnabled ? "Voice ON" : "Voice OFF"}</span>
          </button>

          {isSpeaking && (
            <button
              onClick={stopSpeaking}
              className="p-1.5 rounded-full bg-red-500/15 hover:bg-red-500/25 text-red-500 border border-red-500/30 transition-all text-xs cursor-pointer"
              title="Stop Speaking"
              aria-label="Stop speaking voice response"
            >
              <Square size={13} className="fill-current" />
            </button>
          )}
        </div>
      </header>

      {/* Chat Messages Scroll Container */}
      <div className="flex-1 overflow-y-auto px-1 sm:px-2 pr-1 sm:pr-2 custom-scrollbar flex flex-col gap-3 sm:gap-4 animate-fade-in pb-3 z-10 relative min-h-0">
        {messages.map((msg) => {
          const itemAttachments = msg.attachments || (msg.attachment ? [msg.attachment] : []);

          return (
            <div key={msg.id} className={`flex ${msg.role === "user" ? "justify-end" : "justify-start"} w-full`}>
              <div className={`max-w-[94%] sm:max-w-[85%] md:max-w-[75%] rounded-2xl relative ${
                msg.role === "user" 
                  ? "flex flex-col items-end"
                  : "w-full"
              }`}>
                {/* Bubble Container */}
                <div className={`p-3.5 sm:p-4 rounded-2xl w-full ${
                  msg.role === "user"
                    ? `${getUserBubbleGradient()} rounded-br-xs`
                    : "glass-card text-[var(--theme-text-primary)] rounded-2xl rounded-bl-xs shadow-md"
                }`}>

                  {/* Multimodal Attachments rendering */}
                  {itemAttachments.length > 0 && (
                    <div className="flex flex-col gap-2 mb-2 w-full">
                      {itemAttachments.map((att, attIdx) => (
                        <div key={att.id || attIdx}>
                          {att.isImage ? (
                            <ImageAttachment
                              name={att.name}
                              url={att.url}
                              size={att.size}
                            />
                          ) : (
                            <FileAttachment
                              name={att.name}
                              size={att.size}
                              url={att.url}
                            />
                          )}
                        </div>
                      ))}
                    </div>
                  )}

                  {/* Message Content */}
                  {msg.role === "user" ? (
                    editingMessageId === msg.id ? (
                      <div className="w-full mt-1 flex flex-col gap-2">
                        <textarea
                          value={editText}
                          onChange={(e) => setEditText(e.target.value)}
                          className="w-full bg-black/25 text-white p-2.5 rounded-xl border border-white/20 text-sm outline-hidden resize-none min-h-[70px]"
                          rows={2}
                          autoFocus
                        />
                        <div className="flex items-center justify-end gap-2 text-xs">
                          <button
                            type="button"
                            onClick={handleCancelEdit}
                            className="px-2.5 py-1 rounded-lg bg-black/20 hover:bg-black/35 text-white/80 cursor-pointer"
                          >
                            Cancel
                          </button>
                          <button
                            type="button"
                            onClick={() => handleSaveEdit(msg.id)}
                            className="px-3 py-1 rounded-lg bg-white/25 hover:bg-white/35 text-white font-medium cursor-pointer"
                          >
                            Save & Submit
                          </button>
                        </div>
                      </div>
                    ) : (
                      <p className="whitespace-pre-wrap leading-relaxed text-sm sm:text-[15px] font-normal break-words">
                        {msg.text}
                      </p>
                    )
                  ) : (
                    <MarkdownMessage content={msg.text} />
                  )}

                  {msg.clientAction?.kind === "browser_navigation" && <BrowserAction action={msg.clientAction} />}
                  {msg.clientAction?.kind === "desktop_launch" && <DesktopAction action={msg.clientAction} />}

                  {/* Actions Bar */}
                  {msg.role === "sarla" ? (
                    <MessageActions
                      role="sarla"
                      text={msg.text}
                      isSpeaking={isSpeaking && speakingMessageId === msg.id}
                      onListen={() => speakText(msg.text, undefined, msg.id)}
                    />
                  ) : (
                    editingMessageId !== msg.id && (
                      <MessageActions
                        role="user"
                        text={msg.text}
                        onEdit={() => handleStartEdit(msg.id, msg.text)}
                      />
                    )
                  )}
                </div>
              </div>
            </div>
          );
        })}

        {/* Loading Indicator */}
        {isLoading && (
          <div className="flex justify-start">
            <div className="glass-card p-3 sm:p-3.5 rounded-2xl rounded-bl-none flex items-center gap-2 shadow-xs">
              <div className="w-2 h-2 rounded-full bg-[var(--accent)] animate-pulse" style={{ animationDelay: "0ms" }}></div>
              <div className="w-2 h-2 rounded-full bg-[var(--accent)] animate-pulse" style={{ animationDelay: "150ms" }}></div>
              <div className="w-2 h-2 rounded-full bg-[var(--accent)] animate-pulse" style={{ animationDelay: "300ms" }}></div>
              <span className="text-xs text-[var(--theme-text-secondary)] font-medium ml-1">Sarala is thinking...</span>
            </div>
          </div>
        )}
        <div ref={messagesEndRef} />
      </div>

      {/* Pinned Bottom Chat Composer */}
      <div className="pt-1.5 sm:pt-2 pb-safe animate-fade-in z-10 relative shrink-0">
        <div className="w-full max-w-4xl mx-auto glass-panel p-1.5 sm:p-2.5 rounded-2xl flex flex-col shadow-[0_15px_40px_-5px_rgba(0,0,0,0.15)]">
          
          {/* Pending Attachment Chip */}
          {attachedFile && (
            <div className="flex items-center gap-2 px-3 py-1.5 mb-1.5 bg-[var(--accent)]/15 border border-[var(--accent)]/30 rounded-xl text-xs text-[var(--theme-text-primary)] w-fit animate-fade-in mx-1">
              {attachedFile.isImage && attachedFile.url ? (
                <img
                  src={attachedFile.url}
                  alt={attachedFile.name}
                  className="w-7 h-7 object-cover rounded-md border border-white/20"
                />
              ) : (
                <Paperclip size={14} className="text-[var(--accent)] shrink-0" />
              )}
              <div className="flex flex-col min-w-0">
                <span className="font-medium truncate max-w-[180px] sm:max-w-[240px]">{attachedFile.name}</span>
                <span className="text-[10px] text-[var(--theme-text-muted)] font-mono">{attachedFile.size}</span>
              </div>
              <button 
                type="button"
                onClick={() => setAttachedFile(null)} 
                className="ml-1 text-[var(--theme-text-muted)] hover:text-red-400 p-1 rounded-full cursor-pointer focus:outline-hidden"
                title="Remove attachment"
                aria-label="Remove attachment"
              >
                <X size={13} />
              </button>
            </div>
          )}

          <div className="flex items-center px-1 sm:px-2 py-1 sm:py-1.5">
            <button
              type="button"
              onClick={() => fileInputRef.current?.click()}
              disabled={isUploadingFile || isLoading}
              className={`p-1.5 min-w-[36px] min-h-[36px] flex items-center justify-center text-[var(--theme-text-muted)] hover:text-[var(--theme-text-primary)] active:scale-95 transition-all cursor-pointer focus:outline-hidden ${
                isUploadingFile ? "opacity-60 cursor-not-allowed" : ""
              }`}
              title={isUploadingFile ? "Uploading file..." : "Upload File or Image"}
              aria-label={isUploadingFile ? "Uploading file" : "Upload File or Image"}
            >
              {isUploadingFile ? (
                <RefreshCw size={19} className="animate-spin text-[var(--accent)]" />
              ) : (
                <Paperclip size={19} />
              )}
            </button>
            <input
              type="file"
              ref={fileInputRef}
              onChange={handleFileUpload}
              className="hidden"
              accept=".pdf,.txt,.md,.docx,.csv,.xlsx,.png,.jpg,.jpeg,.webp"
            />

            <input
              type="text"
              value={input}
              onChange={(e) => setInput(e.target.value)}
              onKeyDown={handleKeyDown}
              placeholder={
                isRecording 
                  ? "Listening..." 
                  : attachedFile 
                    ? `Ask about ${attachedFile.name}...` 
                    : "Ask Sarla anything..."
              }
              className="flex-1 bg-transparent border-none outline-none px-2 sm:px-3 text-[var(--theme-text-primary)] placeholder-[var(--theme-text-muted)] text-sm font-normal min-w-0"
            />
            
            <div className="flex items-center gap-1.5 sm:gap-2 shrink-0">
              <button 
                type="button"
                onClick={toggleRecording}
                className={`flex items-center justify-center w-9 h-9 sm:w-10 sm:h-10 rounded-xl transition-all cursor-pointer active:scale-95 focus:outline-hidden ${
                  isRecording 
                    ? "bg-red-500/20 text-red-500 border border-red-500/50 animate-pulse" 
                    : "glass-button text-[var(--theme-text-secondary)] hover:text-[var(--theme-text-primary)]"
                }`}
                title="Voice Input"
                aria-label={isRecording ? "Stop voice input" : "Start voice input"}
              >
                {isRecording ? <MicOff size={16} /> : <Mic size={16} />}
              </button>
              <button 
                type="button"
                onClick={handleSend}
                disabled={(!input.trim() && !attachedFile) || isLoading}
                className={`w-9 h-9 sm:w-10 sm:h-10 rounded-xl ${getSendButtonGradient()} disabled:opacity-40 text-white flex items-center justify-center transition-all shadow-md active:scale-95 cursor-pointer focus:outline-hidden`}
                title="Send"
                aria-label="Send message"
              >
                <Send size={15} />
              </button>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}

export default function ChatbotPage() {
  return (
    <Suspense fallback={
      <div className="flex h-full w-full items-center justify-center bg-black/40">
        <div className="flex flex-col items-center gap-3">
          <div className="w-8 h-8 rounded-full border-2 border-indigo-500 border-t-transparent animate-spin" />
          <p className="text-xs text-slate-400">Loading conversation...</p>
        </div>
      </div>
    }>
      <ChatbotContent />
    </Suspense>
  );
}
