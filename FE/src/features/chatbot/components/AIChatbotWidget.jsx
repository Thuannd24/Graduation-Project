import React, { useState, useEffect, useRef } from "react";
import { Link, useLocation } from "react-router-dom";
import { motion, AnimatePresence } from "framer-motion";
import Icon from "../../../components/common/Icon.jsx";
import { aiApi } from "../../../services/aiApi.ts";
import { formatVnd } from "../../../utils/format.js";
import { chatApi } from "../../../services/chatApi.ts";
import { createWebSocketClient } from "../../../services/websocketService.ts";
import keycloak from "../../../services/keycloak.js";

// Import transparent robot poses
import robot1 from "../../../assets/images/robot1.png";
import robot2 from "../../../assets/images/robot2.png";
import robot3 from "../../../assets/images/robot3.png";

/* ===================== Animated Robot Mascot ===================== */
function AnimatedRobotMascot({ waving = true, size = 56 }) {
  const [frame, setFrame] = useState(1); // Default to middle winking pose (robot2)

  useEffect(() => {
    if (!waving) {
      setFrame(1);
      return;
    }

    // Cycle through poses: robot1 (Left Wave) -> robot2 (Wink) -> robot3 (Both Wave) -> robot2 (Wink)
    const sequence = [0, 1, 2, 1];
    let seqIdx = 0;

    const interval = setInterval(() => {
      setFrame(sequence[seqIdx]);
      seqIdx = (seqIdx + 1) % sequence.length;
    }, 3000);

    return () => clearInterval(interval);
  }, [waving]);

  const images = [robot1, robot2, robot3];

  return (
    <div
      style={{
        width: `${size}px`,
        height: `${size}px`,
        position: "relative",
        display: "flex",
        alignItems: "center",
        justifyContent: "center",
      }}
      className="bg-transparent select-none pointer-events-none"
    >
      <AnimatePresence mode="popLayout">
        <motion.img
          key={frame}
          src={images[frame]}
          alt="ArecoX Robot Mascot"
          initial={{ opacity: 0, scale: 0.95 }}
          animate={{ opacity: 1, scale: 1 }}
          exit={{ opacity: 0, scale: 0.95 }}
          transition={{ duration: 0.4, ease: "easeInOut" }}
          style={{
            width: "100%",
            height: "100%",
            objectFit: "contain",
            position: "absolute",
          }}
        />
      </AnimatePresence>
    </div>
  );
}

/* ===================== Structured lookup cards (order/points/voucher/warranty) ===================== */
const ORDER_STATUS_BADGE_STYLES = {
  PENDING: "bg-amber-50 text-amber-700 dark:bg-amber-950/30 dark:text-amber-400",
  AWAITING_PAYMENT: "bg-amber-50 text-amber-700 dark:bg-amber-950/30 dark:text-amber-400",
  CONFIRMED: "bg-blue-50 text-blue-700 dark:bg-blue-950/30 dark:text-blue-400",
  PROCESSING: "bg-blue-50 text-blue-700 dark:bg-blue-950/30 dark:text-blue-400",
  SHIPPED: "bg-indigo-50 text-indigo-700 dark:bg-indigo-950/30 dark:text-indigo-400",
  DELIVERED: "bg-emerald-50 text-emerald-700 dark:bg-emerald-950/30 dark:text-emerald-400",
  CANCELLED: "bg-rose-50 text-rose-700 dark:bg-rose-950/30 dark:text-rose-400",
  RETURNING: "bg-orange-50 text-orange-700 dark:bg-orange-950/30 dark:text-orange-400",
  RETURNED: "bg-slate-100 text-slate-600 dark:bg-slate-800 dark:text-slate-400",
  REFUNDED: "bg-slate-100 text-slate-600 dark:bg-slate-800 dark:text-slate-400"
};
const DEFAULT_STATUS_BADGE = "bg-slate-100 text-slate-600 dark:bg-slate-800 dark:text-slate-400";

function ChatCardView({ card }) {
  if (!card) return null;

  if (card.type === "order_status") {
    const badgeClass = ORDER_STATUS_BADGE_STYLES[card.statusCode] || DEFAULT_STATUS_BADGE;
    return (
      <div className="mt-3 pt-3 border-t border-slate-100 dark:border-slate-800">
        <div className="flex items-center gap-2.5 p-3 bg-slate-50 dark:bg-slate-900 border border-slate-100 dark:border-slate-800 rounded-xl">
          <div className="p-2 bg-white dark:bg-slate-950 rounded-lg border border-slate-100 dark:border-slate-800 shrink-0">
            <Icon name="local_shipping" className="text-rose-600 text-base" />
          </div>
          <div className="flex-1 min-w-0">
            <div className="flex items-center justify-between gap-2">
              <span className="font-extrabold text-[10px] text-slate-800 dark:text-slate-200">
                Đơn hàng #{card.orderId}
              </span>
              <span className={`text-[8px] font-black px-2 py-0.5 rounded-full whitespace-nowrap ${badgeClass}`}>
                {card.statusLabel}
              </span>
            </div>
            {card.trackingCode && (
              <p className="text-[9px] text-slate-500 dark:text-slate-400 mt-1">
                Mã vận đơn: <span className="font-mono font-bold">{card.trackingCode}</span>
              </p>
            )}
            {card.finalAmount != null && (
              <p className="text-[10px] text-rose-600 dark:text-rose-400 font-extrabold mt-0.5">
                {formatVnd(card.finalAmount)}
              </p>
            )}
          </div>
        </div>
      </div>
    );
  }

  if (card.type === "order_list" && Array.isArray(card.orders) && card.orders.length > 0) {
    return (
      <div className="mt-3 pt-3 border-t border-slate-100 dark:border-slate-800 space-y-1.5">
        {card.orders.map((o) => (
          <Link
            key={o.orderId}
            to={`/order/${o.orderId}`}
            className="flex items-center gap-2.5 p-2.5 bg-slate-50 dark:bg-slate-900 border border-slate-100 dark:border-slate-800 rounded-xl hover:border-rose-200 transition-colors"
          >
            <div className="flex-1 min-w-0">
              <div className="flex items-center justify-between gap-2">
                <span className="font-extrabold text-[10px] text-slate-800 dark:text-slate-200">
                  Đơn #{o.orderId}{o.createdAt ? ` · ${o.createdAt}` : ""}
                </span>
                <span className={`text-[8px] font-black px-2 py-0.5 rounded-full whitespace-nowrap ${ORDER_STATUS_BADGE_STYLES[o.statusCode] || DEFAULT_STATUS_BADGE}`}>
                  {o.statusLabel}
                </span>
              </div>
              {o.firstProductName && (
                <p className="text-[9px] text-slate-500 dark:text-slate-400 mt-0.5 line-clamp-1">
                  {o.firstProductName}{o.itemCount > 1 ? ` và ${o.itemCount - 1} sản phẩm khác` : ""}
                </p>
              )}
              {o.finalAmount != null && (
                <p className="text-[10px] text-rose-600 dark:text-rose-400 font-extrabold mt-0.5">{formatVnd(o.finalAmount)}</p>
              )}
            </div>
            <Icon name="chevron_right" className="text-slate-400 text-sm shrink-0" />
          </Link>
        ))}
      </div>
    );
  }

  if (card.type === "loyalty") {
    return (
      <div className="mt-3 pt-3 border-t border-slate-100 dark:border-slate-800">
        <div className="flex items-center gap-3 p-3 bg-gradient-to-br from-amber-50 to-rose-50 dark:from-amber-950/20 dark:to-rose-950/10 border border-amber-100 dark:border-amber-900/30 rounded-xl">
          <div className="p-2 bg-white dark:bg-slate-950 rounded-full border border-amber-200 dark:border-amber-900/40 shrink-0">
            <Icon name="workspace_premium" className="text-amber-500 text-lg" />
          </div>
          <div className="flex-1 min-w-0">
            <p className="font-black text-sm text-slate-800 dark:text-slate-100">
              {card.points.toLocaleString("vi-VN")} điểm
            </p>
            <p className="text-[9px] text-slate-500 dark:text-slate-400">
              Tương đương {formatVnd(card.value)} giảm giá
            </p>
          </div>
        </div>
      </div>
    );
  }

  if (card.type === "vouchers") {
    return (
      <div className="mt-3 grid grid-cols-1 gap-2 pt-3 border-t border-slate-100 dark:border-slate-800">
        {card.vouchers.map((v, idx) => (
          <div
            key={idx}
            className="flex items-center gap-3 p-2.5 bg-gradient-to-r from-rose-50 to-white dark:from-rose-950/20 dark:to-slate-900 border border-dashed border-rose-200 dark:border-rose-900/40 rounded-xl"
          >
            <div className="p-2 bg-rose-600 rounded-lg shrink-0">
              <Icon name="confirmation_number" className="text-white text-base" />
            </div>
            <div className="flex-1 min-w-0">
              <p className="font-extrabold text-[10px] text-slate-800 dark:text-slate-200 truncate">{v.title}</p>
              <p className="text-[9px] text-slate-500 dark:text-slate-400 font-mono">
                {v.code} · HSD {v.expiresAt}
              </p>
            </div>
          </div>
        ))}
      </div>
    );
  }

  if (card.type === "warranty") {
    return (
      <div className="mt-3 grid grid-cols-1 gap-2 pt-3 border-t border-slate-100 dark:border-slate-800">
        {card.items.map((item, idx) => (
          <div
            key={idx}
            className="flex items-center gap-3 p-2.5 bg-slate-50 dark:bg-slate-900 border border-slate-100 dark:border-slate-800 rounded-xl"
          >
            <div className={`p-2 rounded-lg shrink-0 ${item.active ? "bg-emerald-50 dark:bg-emerald-950/20" : "bg-slate-100 dark:bg-slate-800"}`}>
              <Icon
                name={item.active ? "verified_user" : "gpp_bad"}
                className={`text-base ${item.active ? "text-emerald-600" : "text-slate-400"}`}
              />
            </div>
            <div className="flex-1 min-w-0">
              <p className="font-extrabold text-[10px] text-slate-800 dark:text-slate-200 truncate">
                {item.productName}
              </p>
              <p className="text-[9px] text-slate-500 dark:text-slate-400">
                {item.active
                  ? `Còn bảo hành${item.daysRemaining != null ? ` · ${item.daysRemaining} ngày` : ""}`
                  : "Đã hết bảo hành"} · HSD {item.expiry}
              </p>
            </div>
          </div>
        ))}
      </div>
    );
  }

  return null;
}

const STARTER_PROMPTS = [
  { text: "Tư vấn điện thoại tầm 10 đến 15 triệu", icon: "smartphone" },
  { text: "Chính sách đổi trả ra sao?", icon: "shield" },
  { text: "Tìm sản phẩm đang giảm giá", icon: "local_offer" },
  { text: "Yêu cầu gặp nhân viên trực tuyến", icon: "support_agent" }
];

export default function AIChatbotWidget() {
  const location = useLocation();
  const [popupText, setPopupText] = useState("ArecoX xin chào! 👋");
  const [isOpen, setIsOpen] = useState(false);
  // Bong bóng chào chỉ hiện ngắn và không hiện lại trong phiên nếu khách đã tắt (tránh che nội dung trang).
  const [showPopup, setShowPopup] = useState(() => {
    try {
      return sessionStorage.getItem("arecox_greeting_dismissed") !== "1";
    } catch {
      return true;
    }
  });
  const [messages, setMessages] = useState([]);
  const [inputValue, setInputValue] = useState("");
  const [loading, setLoading] = useState(false);
  const [isEscalated, setIsEscalated] = useState(false);
  
  // Persistent guest identifier
  const [guestId] = useState(() => {
    let id = localStorage.getItem("arecox_guest_chat_id");
    if (!id) {
      id = "guest_" + Math.random().toString(36).substr(2, 9) + "_" + Date.now();
      localStorage.setItem("arecox_guest_chat_id", id);
    }
    return id;
  });

  const clientId = keycloak.authenticated ? keycloak.subject : guestId;
  const clientName = keycloak.authenticated ? (keycloak.tokenParsed?.name || "Khách hàng") : "Khách vãng lai";

  const [dbRoom, setDbRoom] = useState(null);
  const stompClientRef = useRef(null);
  const messagesEndRef = useRef(null);
  const fileInputRef = useRef(null);
  const chatImageInputRef = useRef(null);

  // Initialize with greeting message
  useEffect(() => {
    if (messages.length === 0) {
      setMessages([
        {
          id: "welcome",
          sender: "assistant",
          text: "Xin chào! Tôi là ArecoX AI - Trợ lý mua sắm thông minh của bạn. Tôi có thể tư vấn sản phẩm ở mọi ngành hàng, chính sách đổi trả, hoặc tìm sản phẩm theo hình ảnh. Bạn cần tôi hỗ trợ gì hôm nay?",
          timestamp: new Date()
        }
      ]);
    }
  }, [messages]);

  // Scroll to bottom when new message arrives
  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, loading]);

  // Listen to route changes to show login prompt or standard prompt
  useEffect(() => {
    if (location.pathname === "/login") {
      setPopupText("Đăng nhập nhận ưu đãi ArecoX Member! 🎁");
      setShowPopup(true);
      
      const timer = setTimeout(() => {
        setShowPopup(false);
      }, 3500);
      return () => clearTimeout(timer);
    } else {
      setPopupText("ArecoX xin chào! 👋");
      const timer = setTimeout(() => {
        setShowPopup(false);
      }, 6000);
      return () => clearTimeout(timer);
    }
  }, [location.pathname]);

  // Load chat session room and history from database when widget is opened
  useEffect(() => {
    if (!isOpen) {
      if (stompClientRef.current) {
        stompClientRef.current.deactivate();
        stompClientRef.current = null;
      }
      return;
    }

    const initChatRoom = async () => {
      try {
        setLoading(true);
        const room = await chatApi.getOrCreateRoom(guestId, clientName);
        setDbRoom(room);

        const status = room.status;
        const escalated = status === "ACTIVE" || status === "WAITING";
        setIsEscalated(escalated);

        const historyPage = await chatApi.getMyMessages(room.id, guestId, 0, 50);
        if (historyPage && historyPage.content) {
          const historyMsgs = historyPage.content
            .map((msg) => ({
              id: msg.id,
              sender: msg.senderRole === "SYSTEM" ? "system" : (msg.senderId === clientId ? "user" : "assistant"),
              text: msg.type === "IMAGE" ? "" : msg.content,
              imageUrl: msg.type === "IMAGE" ? msg.content : undefined,
              timestamp: new Date(msg.createdAt)
            }))
            .reverse();
          
          if (historyMsgs.length > 0) {
            setMessages(historyMsgs);
          }
        }
      } catch (err) {
        console.error("Failed to load chat room history", err);
      } finally {
        setLoading(false);
      }
    };

    initChatRoom();
  }, [isOpen, guestId, clientName, clientId]);

  const roomId = dbRoom?.id;

  // Establish WebSocket connection when room is ready
  useEffect(() => {
    if (!roomId) return;

    const client = createWebSocketClient({
      guestId,
      roomId,
      onConnect: () => {
        console.log("WebSocket connected to room: " + roomId);
      },
      onMessageReceived: (payload) => {
        if (payload.senderRole === "STAFF") {
          setIsEscalated(true);
        }

        if (payload.type === "SYSTEM_ROOM_CLOSED") {
          setIsEscalated(false);
          setDbRoom((prev) => (prev ? { ...prev, status: "CLOSED" } : prev));
        }

        const stompMsg = {
          id: payload.id || "sys_" + Date.now(),
          sender: payload.senderRole === "SYSTEM" ? "system" : (payload.senderId === clientId ? "user" : "assistant"),
          text: payload.type === "IMAGE" ? "" : payload.content,
          imageUrl: payload.type === "IMAGE" ? payload.content : undefined,
          timestamp: payload.createdAt ? new Date(payload.createdAt) : new Date()
        };

        setMessages((prev) => {
          if (stompMsg.id && prev.some((m) => m.id === stompMsg.id)) return prev;
          return [...prev, stompMsg];
        });
      }
    });

    client.activate();
    stompClientRef.current = client;

    return () => {
      client.deactivate();
      stompClientRef.current = null;
    };
  }, [roomId, guestId, clientId]);

  const requestStaffHandover = async () => {
    if (!dbRoom || dbRoom.status === "CLOSED") return;
    try {
      setLoading(true);
      const updatedRoom = await chatApi.handoverToStaff(dbRoom.id, guestId);
      setDbRoom(updatedRoom);
      setIsEscalated(true);

      const systemMsg = {
        id: "sys_" + Date.now(),
        sender: "system",
        text: updatedRoom.status === "ACTIVE"
          ? `Đã kết nối với nhân viên hỗ trợ: ${updatedRoom.staffName || "Nhân viên"}`
          : "Hiện chưa có nhân viên trực tuyến. Tin nhắn của bạn đã được lưu và báo cho bộ phận hỗ trợ; nhân viên sẽ phản hồi tại đây trong giờ làm việc (8:00–22:00).",
        timestamp: new Date()
      };
      setMessages((prev) => [...prev, systemMsg]);
    } catch (err) {
      console.error("Failed to handover session to staff", err);
    } finally {
      setLoading(false);
    }
  };

  const handleSend = async (textToSend, imageBase64) => {
    if (!textToSend.trim() && !imageBase64) return;

    setInputValue("");

    if (isEscalated) {
      if (dbRoom?.status === "CLOSED") {
        setMessages((prev) => [
          ...prev,
          {
            id: "sys_closed_" + Date.now(),
            sender: "system",
            text: "Phiên hỗ trợ này đã kết thúc. Bấm nút làm mới để bắt đầu cuộc trò chuyện mới.",
            timestamp: new Date()
          }
        ]);
        return;
      }
      if (stompClientRef.current && stompClientRef.current.connected && dbRoom) {
        stompClientRef.current.publish({
          destination: "/app/chat.sendMessage",
          body: JSON.stringify({
            roomId: dbRoom.id,
            content: textToSend.trim(),
            type: "TEXT"
          })
        });
      } else {
        console.warn("WebSocket is not connected. Message not sent.");
      }
      return;
    }

    if (textToSend.trim() === "Yêu cầu gặp nhân viên trực tuyến") {
      await requestStaffHandover();
      return;
    }

    const userMsg = {
      id: "msg_" + Date.now(),
      sender: "user",
      text: textToSend || "Đã gửi một hình ảnh",
      timestamp: new Date()
    };
    setMessages((prev) => [...prev, userMsg]);
    setLoading(true);

    try {
      const response = await aiApi.sendMessage(textToSend, imageBase64, dbRoom?.id || guestId);

      const assistantMsg = {
        id: "msg_" + (Date.now() + 1),
        sender: "assistant",
        text: response.message,
        timestamp: new Date(),
        products: response.products,
        card: response.card
      };

      if (response.intent === "escalate") {
        if (dbRoom) {
          const updatedRoom = await chatApi.handoverToStaff(dbRoom.id, guestId);
          setDbRoom(updatedRoom);
          setIsEscalated(true);

          const systemMsg = {
            id: "sys_" + Date.now(),
            sender: "system",
            text: updatedRoom.status === "ACTIVE" 
              ? `Đã kết nối với nhân viên hỗ trợ: ${updatedRoom.staffName || "Nhân viên"}` 
              : "Rất xin lỗi vì trải nghiệm chưa tốt. Hiện chưa có nhân viên trực tuyến; tin nhắn của bạn đã được lưu và báo cho bộ phận hỗ trợ, nhân viên sẽ phản hồi tại đây trong giờ làm việc (8:00–22:00).",
            timestamp: new Date()
          };
          setMessages((prev) => [...prev, assistantMsg, systemMsg]);
          setLoading(false);
          return;
        }
      }

      setMessages((prev) => [...prev, assistantMsg]);
    } catch (err) {
      setMessages((prev) => [
        ...prev,
        {
          id: "msg_err",
          sender: "system",
          text: "Đã xảy ra lỗi kết nối với máy chủ AI. Vui lòng thử lại sau.",
          timestamp: new Date()
        }
      ]);
    } finally {
      setLoading(false);
    }
  };

  const handleImageUpload = (e) => {
    const file = e.target.files?.[0];
    if (!file) return;

    const reader = new FileReader();
    reader.onload = () => {
      handleSend("Tìm kiếm sản phẩm tương tự từ hình ảnh tải lên này", reader.result);
    };
    reader.readAsDataURL(file);
  };

  const handleChatImageUpload = async (e) => {
    const file = e.target.files?.[0];
    e.target.value = "";
    if (!file || !dbRoom) return;

    if (dbRoom.status === "CLOSED") {
      setMessages((prev) => [
        ...prev,
        {
          id: "sys_closed_" + Date.now(),
          sender: "system",
          text: "Phiên hỗ trợ này đã kết thúc. Bấm nút làm mới để bắt đầu cuộc trò chuyện mới.",
          timestamp: new Date()
        }
      ]);
      return;
    }

    try {
      setLoading(true);
      const { url } = await chatApi.uploadImage(dbRoom.id, file, guestId);
      if (stompClientRef.current && stompClientRef.current.connected) {
        stompClientRef.current.publish({
          destination: "/app/chat.sendMessage",
          body: JSON.stringify({
            roomId: dbRoom.id,
            content: url,
            type: "IMAGE"
          })
        });
      }
    } catch (err) {
      console.error("Failed to upload chat image", err);
      setMessages((prev) => [
        ...prev,
        {
          id: "sys_upload_err_" + Date.now(),
          sender: "system",
          text: "Không thể gửi ảnh. Vui lòng thử lại.",
          timestamp: new Date()
        }
      ]);
    } finally {
      setLoading(false);
    }
  };

  const triggerFileInput = () => {
    fileInputRef.current?.click();
  };

  const triggerChatImageInput = () => {
    chatImageInputRef.current?.click();
  };

  const resetChat = async () => {
    if (dbRoom) {
      try {
        await chatApi.closeMyRoom(dbRoom.id, guestId);
        const newRoom = await chatApi.getOrCreateRoom(guestId, clientName);
        setDbRoom(newRoom);
      } catch (err) {
        console.error("Failed to reset chat room", err);
      }
    }
    setIsEscalated(false);
    setMessages([
      {
        id: "welcome_" + Date.now(),
        sender: "assistant",
        text: "Hội thoại đã được làm mới. Tôi là ArecoX AI, tôi có thể hỗ trợ gì cho bạn?",
        timestamp: new Date()
      }
    ]);
  };

  const openChatFromPopup = () => {
    setIsOpen(true);
    setShowPopup(false);
  };

  return (
    <div className="fixed bottom-6 right-6 z-50 flex flex-col items-end">
      {/* 1. Welcoming Speech Bubble (Only show when chat is closed and showPopup is active) */}
      <AnimatePresence>
        {!isOpen && showPopup && (
          <motion.div
            initial={{ opacity: 0, scale: 0.8, y: 15 }}
            animate={{ opacity: 1, scale: 1, y: 0 }}
            exit={{ opacity: 0, scale: 0.8, y: 15 }}
            transition={{ duration: 0.35, ease: "easeOut" }}
            onClick={openChatFromPopup}
            className="absolute bottom-28 right-2 mb-3 w-52 bg-[#fdfbf7] dark:bg-[#1a1715] text-[#c82229] dark:text-rose-400 p-2.5 rounded-2xl shadow-xl border border-[#e6dfd0] dark:border-[#2a2522] flex items-center justify-between gap-2.5 z-50 cursor-pointer hover:scale-102 transition-all group"
          >
            <div className="flex-1 min-w-0 pr-1 text-center">
              <p className="text-[13.5px] font-black text-[#c82229] dark:text-rose-400 leading-normal m-0">
                {popupText}
              </p>
            </div>
            <button
              type="button"
              onClick={(e) => {
                e.stopPropagation();
                setShowPopup(false);
                try {
                  sessionStorage.setItem("arecox_greeting_dismissed", "1");
                } catch {
                  // bỏ qua khi trình duyệt chặn storage
                }
              }}
              className="text-[#968e7d] hover:text-[#c82229] dark:hover:text-rose-400 bg-transparent border-none cursor-pointer p-0.5 shrink-0"
              title="Đóng thông báo"
            >
              <Icon name="close" className="text-xs" />
            </button>
            {/* Pop-up triangle anchor */}
            <div className="absolute -bottom-1.5 right-10 w-3 h-3 bg-[#fdfbf7] dark:bg-[#1a1715] border-r border-b border-[#e6dfd0] dark:border-[#2a2522] transform rotate-45"></div>
          </motion.div>
        )}
      </AnimatePresence>

      {/* 2. Chat Widget Window */}
      <AnimatePresence>
        {isOpen && (
          <motion.div
            initial={{ opacity: 0, y: 50, scale: 0.9 }}
            animate={{ opacity: 1, y: 0, scale: 1 }}
            exit={{ opacity: 0, y: 50, scale: 0.9 }}
            transition={{ duration: 0.25, ease: "easeOut" }}
            className="w-[320px] sm:w-[350px] h-[480px] bg-white dark:bg-slate-900 rounded-2xl shadow-2xl border border-slate-200 dark:border-slate-800 flex flex-col overflow-hidden mb-4 mr-0 sm:mr-2"
          >
            {/* Header */}
            <header className="bg-gradient-to-r from-[#c82229] to-[#ec5158] text-white p-3.5 flex items-center justify-between shadow-md">
              <div className="flex items-center gap-2.5">
                <div className="w-9 h-9 rounded-full bg-white/20 flex items-center justify-center border border-white/30 overflow-hidden relative">
                  <img src={robot3} alt="Robot Avatar" className="w-7 h-7 object-contain" />
                </div>
                <div>
                  <h3 className="font-extrabold text-xs tracking-tight">ArecoX AI Assistant</h3>
                  <p className="text-[9px] text-white/80 font-medium">
                    {isEscalated ? "Hỗ trợ trực tiếp bởi Nhân Viên" : "Trực tuyến • Phản hồi tức thì"}
                  </p>
                </div>
              </div>
              <div className="flex items-center gap-2">
                {!isEscalated && (
                  <button
                    onClick={requestStaffHandover}
                    className="p-1.5 hover:bg-white/10 rounded-lg text-white/80 hover:text-white transition-colors cursor-pointer border-none bg-transparent"
                    title="Yêu cầu gặp nhân viên trực tuyến"
                  >
                    <Icon name="support_agent" className="text-sm" />
                  </button>
                )}
                <button
                  onClick={resetChat}
                  className="p-1.5 hover:bg-white/10 rounded-lg text-white/80 hover:text-white transition-colors cursor-pointer border-none bg-transparent"
                  title="Làm mới hội thoại"
                >
                  <Icon name="refresh" className="text-sm" />
                </button>
                <button
                  onClick={() => setIsOpen(false)}
                  className="p-1.5 hover:bg-white/10 rounded-lg text-white/80 hover:text-white transition-colors cursor-pointer border-none bg-transparent"
                  title="Thu nhỏ"
                >
                  <Icon name="close" className="text-sm" />
                </button>
              </div>
            </header>

            {/* Escalation Notification Bar */}
            {isEscalated && (
              <div className="bg-amber-50 dark:bg-amber-950/20 border-b border-amber-200 dark:border-amber-900/30 px-4 py-2 flex items-center justify-between">
                <span className="text-[10px] font-bold text-amber-800 dark:text-amber-300 flex items-center gap-1">
                  <Icon name="support_agent" className="text-xs" />
                  Đã chuyển giao tư vấn viên trực tiếp
                </span>
                <button
                  onClick={() => setIsEscalated(false)}
                  className="text-[9px] text-rose-600 dark:text-rose-400 font-bold hover:underline bg-transparent border-none cursor-pointer"
                >
                  Bật lại AI
                </button>
              </div>
            )}

            {/* Messages Area */}
            <div className="flex-1 overflow-y-auto p-4 space-y-4 bg-slate-50 dark:bg-slate-950/40">
              {messages.map((msg) => (
                <div
                  key={msg.id}
                  className={`flex ${msg.sender === "user" ? "justify-end" : "justify-start"}`}
                >
                  <div
                    className={`max-w-[85%] rounded-2xl shadow-sm ${msg.imageUrl ? "p-1.5" : "px-4 py-2.5"} text-xs ${
                      msg.sender === "user"
                        ? "bg-rose-600 text-white rounded-br-none"
                        : msg.sender === "system"
                        ? "bg-slate-200 dark:bg-slate-800 text-slate-600 dark:text-slate-400 text-center mx-auto"
                        : "bg-white dark:bg-slate-900 border border-slate-100 dark:border-slate-800 text-slate-800 dark:text-slate-200 rounded-bl-none"
                    }`}
                  >
                    {msg.imageUrl ? (
                      <a href={msg.imageUrl} target="_blank" rel="noopener noreferrer">
                        <img
                          src={msg.imageUrl}
                          alt="Ảnh đính kèm"
                          className="max-w-full max-h-48 rounded-xl object-cover"
                        />
                      </a>
                    ) : (
                      <p className="leading-relaxed whitespace-pre-wrap">{msg.text}</p>
                    )}

                    {/* Recommendation Products */}
                    {msg.products && msg.products.length > 0 && (
                      <div className="mt-3 grid grid-cols-1 gap-2 pt-2 border-t border-slate-100 dark:border-slate-800">
                        <p className="text-[9px] font-bold text-slate-400 uppercase tracking-wider">
                          Sản phẩm gợi ý:
                        </p>
                        {msg.products.map((prod) => (
                          <div
                            key={prod.id}
                            className="flex items-center gap-3 p-2 bg-slate-50 dark:bg-slate-900 border border-slate-100 dark:border-slate-800 rounded-xl hover:shadow-sm transition-all"
                          >
                            <img
                              src={prod.image}
                              alt={prod.name}
                              className="w-12 h-12 object-contain bg-white dark:bg-slate-950 rounded-lg p-1 border border-slate-100 dark:border-slate-800 shrink-0"
                            />
                            <div className="flex-1 min-w-0">
                              <h4 className="font-extrabold text-[10px] text-slate-800 dark:text-slate-200 truncate">
                                {prod.name}
                              </h4>
                              <div className="flex items-baseline gap-1.5 mt-0.5">
                                <p className="text-[10px] text-rose-600 dark:text-rose-400 font-extrabold">
                                  {formatVnd(prod.price)}
                                </p>
                                {prod.oldPrice != null && prod.oldPrice > prod.price && (
                                  <p className="text-[9px] text-slate-400 dark:text-slate-500 line-through">
                                    {formatVnd(prod.oldPrice)}
                                  </p>
                                )}
                              </div>
                              {prod.brand && (
                                <span className="text-[8px] font-bold text-slate-400 dark:text-slate-500 uppercase tracking-wide">
                                  {prod.brand}
                                </span>
                              )}
                              {prod.matchScore && (
                                <span className="text-[8px] font-black text-emerald-600 bg-emerald-50 dark:bg-emerald-950/20 px-1 py-0.5 rounded mt-1 inline-block">
                                  Độ khớp: {prod.matchScore}%
                                </span>
                              )}
                            </div>
                            <Link
                              to={`/product/${prod.id}`}
                              onClick={() => setIsOpen(false)}
                              className="p-1.5 bg-rose-50 text-rose-600 hover:bg-rose-600 hover:text-white rounded-lg transition-all shrink-0"
                              title="Xem chi tiết"
                            >
                              <Icon name="arrow_forward" className="text-xs" />
                            </Link>
                          </div>
                        ))}
                      </div>
                    )}

                    {/* Structured lookup card: order status / loyalty points / vouchers / warranty */}
                    <ChatCardView card={msg.card} />
                  </div>
                </div>
              ))}

              {/* Bot loading state */}
              {loading && (
                <div className="flex justify-start">
                  <div className="bg-white dark:bg-slate-900 border border-slate-100 dark:border-slate-800 rounded-2xl rounded-bl-none px-4 py-3 shadow-sm flex items-center gap-1">
                    <span className="w-1.5 h-1.5 bg-slate-400 rounded-full animate-bounce" style={{ animationDelay: "0ms" }}></span>
                    <span className="w-1.5 h-1.5 bg-slate-400 rounded-full animate-bounce" style={{ animationDelay: "150ms" }}></span>
                    <span className="w-1.5 h-1.5 bg-slate-400 rounded-full animate-bounce" style={{ animationDelay: "300ms" }}></span>
                  </div>
                </div>
              )}
              <div ref={messagesEndRef} />
            </div>

            {/* Starter Prompts */}
            {messages.length === 1 && !loading && (
              <div className="p-3 bg-white dark:bg-slate-900 border-t border-slate-100 dark:border-slate-800 grid grid-cols-2 gap-2">
                {STARTER_PROMPTS.map((prompt, idx) => (
                  <button
                    key={idx}
                    onClick={() => handleSend(prompt.text)}
                    className="flex items-center gap-2 p-2 bg-slate-50 dark:bg-slate-950 hover:bg-rose-50 dark:hover:bg-rose-950/20 hover:text-rose-600 text-left border border-slate-100 dark:border-slate-800 rounded-xl transition-all text-[10px] text-slate-600 dark:text-slate-400 font-extrabold cursor-pointer"
                  >
                    <Icon name={prompt.icon} className="text-xs text-rose-600" />
                    <span className="truncate">{prompt.text}</span>
                  </button>
                ))}
              </div>
            )}

            {/* Input Bar */}
            <footer className="p-3 bg-white dark:bg-slate-900 border-t border-slate-200 dark:border-slate-800 flex items-center gap-2">
              {isEscalated ? (
                <>
                  <input
                    type="file"
                    ref={chatImageInputRef}
                    onChange={handleChatImageUpload}
                    accept="image/*"
                    className="hidden"
                  />
                  <button
                    type="button"
                    onClick={triggerChatImageInput}
                    className="w-9 h-9 flex items-center justify-center bg-slate-100 hover:bg-rose-100 hover:text-rose-600 text-slate-500 rounded-full cursor-pointer transition-colors border-none shrink-0"
                    title="Gửi ảnh cho nhân viên hỗ trợ"
                  >
                    <Icon name="attach_file" className="text-sm" />
                  </button>
                </>
              ) : (
                <>
                  <input
                    type="file"
                    ref={fileInputRef}
                    onChange={handleImageUpload}
                    accept="image/*"
                    className="hidden"
                  />
                  <button
                    type="button"
                    onClick={triggerFileInput}
                    className="w-9 h-9 flex items-center justify-center bg-slate-100 hover:bg-rose-100 hover:text-rose-600 text-slate-500 rounded-full cursor-pointer transition-colors border-none shrink-0"
                    title="Tải ảnh tìm kiếm"
                  >
                    <Icon name="photo_camera" className="text-sm" />
                  </button>
                </>
              )}

              <input
                type="text"
                value={inputValue}
                onChange={(e) => setInputValue(e.target.value)}
                onKeyDown={(e) => e.key === "Enter" && handleSend(inputValue)}
                placeholder="Nhập nội dung tin nhắn..."
                className="flex-1 bg-slate-50 dark:bg-slate-950 border border-slate-200 dark:border-slate-800 rounded-full px-4 py-2 text-xs outline-none focus:ring-2 focus:ring-rose-500/20 transition-all dark:text-white"
              />

              <button
                type="button"
                onClick={() => handleSend(inputValue)}
                className="w-9 h-9 flex items-center justify-center bg-rose-600 hover:bg-rose-700 text-white rounded-full cursor-pointer transition-colors border-none shrink-0"
                title="Gửi"
              >
                <Icon name="send" className="text-sm" />
              </button>
            </footer>
          </motion.div>
        )}
      </AnimatePresence>

      {/* 3. Floating Robot Toggle Button */}
      <button
        onClick={() => setIsOpen(!isOpen)}
        className="w-24 h-24 bg-transparent flex items-center justify-center border-none cursor-pointer hover:scale-105 active:scale-95 transition-all select-none relative group overflow-visible"
        title="Trợ lý ArecoX AI"
      >
        <AnimatedRobotMascot waving={!isOpen} size={96} />
        <span className="absolute top-2.5 right-2.5 w-3.5 h-3.5 bg-emerald-400 border-2 border-white dark:border-slate-950 rounded-full"></span>
        <span className="absolute right-28 scale-0 group-hover:scale-100 transition-all bg-slate-950 text-white text-[10px] font-black px-2.5 py-1.5 rounded-lg whitespace-nowrap shadow-md">
          Chat với Trợ lý AI
        </span>
      </button>
    </div>
  );
}
