// Nguon duy nhat ve cam xuc: thu tu (khop EMOTIONS backend), mau (hex), emoji, nhan.
// Dung chung cho canvas overlay, bieu do, badge -> mau nhat quan toan he thong (khop @theme trong index.css).

export const EMOTIONS = ['angry', 'disgust', 'fear', 'happy', 'neutral', 'sad', 'surprise']

export const EMOTION_META = {
  happy: { label: 'Happy', vi: 'Vui vẻ', emoji: '😊', color: '#f5b331' },
  sad: { label: 'Sad', vi: 'Buồn', emoji: '😢', color: '#4f8cff' },
  angry: { label: 'Angry', vi: 'Tức giận', emoji: '😠', color: '#f05252' },
  fear: { label: 'Fear', vi: 'Sợ hãi', emoji: '😨', color: '#a78bfa' },
  surprise: { label: 'Surprise', vi: 'Ngạc nhiên', emoji: '😮', color: '#fb8a3c' },
  disgust: { label: 'Disgust', vi: 'Ghê tởm', emoji: '🤢', color: '#34d399' },
  neutral: { label: 'Neutral', vi: 'Bình thường', emoji: '😐', color: '#94a3b8' },
}

export function emoColor(name) {
  return EMOTION_META[name]?.color || '#94a3b8'
}

export function emoEmoji(name) {
  return EMOTION_META[name]?.emoji || '🙂'
}

export function emoLabel(name) {
  return EMOTION_META[name]?.label || name
}

export function emoVi(name) {
  return EMOTION_META[name]?.vi || name
}
