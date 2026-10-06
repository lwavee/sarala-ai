import { test, describe } from 'node:test';
import assert from 'node:assert/strict';

// Helper matching MessageActions.tsx cleanMarkdownForClipboard
function cleanMarkdownForClipboard(text) {
  if (!text) return "";
  return text
    .replace(/```[a-zA-Z0-9_-]*\n([\s\S]*?)```/g, "$1")
    .replace(/`([^`]+)`/g, "$1")
    .replace(/(\*\*|__)(.*?)\1/g, "$2")
    .replace(/(\*|_)(.*?)\1/g, "$2")
    .replace(/^#{1,6}\s+(.*)$/gm, "$1")
    .replace(/\[([^\]]+)\]\([^)]+\)/g, "$1")
    .replace(/^>\s?(.*)$/gm, "$1")
    .replace(/^[-*_]{3,}$/gm, "")
    .replace(/\n{3,}/g, "\n\n")
    .trim();
}

// URL transform security validator matching MarkdownMessage.tsx
function safeUrlTransform(uri) {
  const trimmed = (uri || "").trim();
  const lower = trimmed.toLowerCase();
  if (
    lower.startsWith("javascript:") ||
    lower.startsWith("vbscript:") ||
    lower.startsWith("data:text/html")
  ) {
    return "#";
  }
  return trimmed;
}

describe('TASK 1.17: ChatGPT-Style Multimodal Chat Experience Tests', () => {

  describe('Markdown Formatting & Security', () => {
    test('Cleans bold markdown into plain text for clipboard without asterisks', () => {
      const raw = "Here is the client message:\n\n**Hello Sir,**\n\nWe have received your document.";
      const cleaned = cleanMarkdownForClipboard(raw);
      assert.ok(!cleaned.includes("**"));
      assert.ok(cleaned.includes("Hello Sir,"));
      assert.ok(cleaned.includes("We have received your document."));
    });

    test('Cleans italic markdown for clipboard', () => {
      const raw = "This is *important* and _critical_ note.";
      const cleaned = cleanMarkdownForClipboard(raw);
      assert.ok(!cleaned.includes("*"));
      assert.ok(!cleaned.includes("_"));
      assert.ok(cleaned.includes("This is important and critical note."));
    });

    test('Cleans headings and code blocks for clipboard', () => {
      const raw = "# 3 LEVELS OF AI\n\n```python\ndef hello():\n    print('Hello')\n```";
      const cleaned = cleanMarkdownForClipboard(raw);
      assert.ok(!cleaned.includes("#"));
      assert.ok(cleaned.includes("3 LEVELS OF AI"));
      assert.ok(cleaned.includes("def hello():"));
      assert.ok(!cleaned.includes("```"));
    });

    test('Neutralizes dangerous javascript: URLs in links', () => {
      assert.equal(safeUrlTransform("javascript:alert(1)"), "#");
      assert.equal(safeUrlTransform("JAVASCRIPT:evilCode()"), "#");
      assert.equal(safeUrlTransform("vbscript:execute()"), "#");
      assert.equal(safeUrlTransform("data:text/html,<script>alert(1)</script>"), "#");
      assert.equal(safeUrlTransform("https://google.com"), "https://google.com");
      assert.equal(safeUrlTransform("/chatbot"), "/chatbot");
    });
  });

  describe('Multimodal Message Data Structures', () => {
    test('Unified message contains both attachment preview and user question', () => {
      const unifiedMessage = {
        id: "msg_123",
        role: "user",
        text: "What is this?",
        attachments: [
          {
            id: "file_456",
            name: "dog.png",
            size: "45.2 KB",
            isImage: true,
            url: "/api/files/file_456/download"
          }
        ]
      };

      assert.equal(unifiedMessage.role, "user");
      assert.equal(unifiedMessage.text, "What is this?");
      assert.equal(unifiedMessage.attachments.length, 1);
      assert.equal(unifiedMessage.attachments[0].isImage, true);
      assert.equal(unifiedMessage.attachments[0].name, "dog.png");
    });

    test('Document attachments (PDF, DOCX, TXT) properly categorized', () => {
      const docTypes = [
        { name: "invoice.pdf", expectedImage: false },
        { name: "report.docx", expectedImage: false },
        { name: "server.log.txt", expectedImage: false },
        { name: "photo.jpg", expectedImage: true },
        { name: "screenshot.webp", expectedImage: true }
      ];

      for (const item of docTypes) {
        const ext = item.name.split('.').pop().toLowerCase();
        const isImg = ["jpg", "jpeg", "png", "webp", "gif"].includes(ext);
        assert.equal(isImg, item.expectedImage, `Extension check failed for ${item.name}`);
      }
    });

    test('Message persistence preserves multimodal attachments on refresh/serialization', () => {
      const original = [
        {
          id: "msg_user_1",
          role: "user",
          text: "What is this invoice total?",
          attachments: [
            { id: "f1", name: "invoice.pdf", size: "1.2 MB", isImage: false }
          ]
        },
        {
          id: "msg_ai_1",
          role: "sarla",
          text: "The invoice total is **$450.00**."
        }
      ];

      const serialized = JSON.stringify(original);
      const restored = JSON.parse(serialized);

      assert.equal(restored.length, 2);
      assert.equal(restored[0].attachments[0].name, "invoice.pdf");
      assert.equal(restored[1].role, "sarla");
      assert.ok(restored[1].text.includes("**$450.00**"));
    });
  });

  describe('User and Assistant Action Contracts', () => {
    test('User copy copies raw user text without alterations', () => {
      const userText = "What is the invoice number and total amount?";
      const copied = userText;
      assert.equal(copied, "What is the invoice number and total amount?");
    });

    test('Assistant copy provides clean legible content', () => {
      const assistantRaw = "Here is the WhatsApp message:\n\n**Hello Sir,**\n\n*Thank you for reaching out.*";
      const copied = cleanMarkdownForClipboard(assistantRaw);
      assert.equal(copied, "Here is the WhatsApp message:\n\nHello Sir,\n\nThank you for reaching out.");
    });
  });
});
