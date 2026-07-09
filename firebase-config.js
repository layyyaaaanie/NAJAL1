import { initializeApp } from "https://www.gstatic.com/firebasejs/10.12.2/firebase-app.js";
import {
  getAuth,
  createUserWithEmailAndPassword,
  signInWithEmailAndPassword,
  signOut,
  onAuthStateChanged
} from "https://www.gstatic.com/firebasejs/10.12.2/firebase-auth.js";
import {
  getFirestore,
  doc,
  getDoc,
  setDoc,
  updateDoc,
  collection,
  getDocs,
  onSnapshot,
  serverTimestamp
} from "https://www.gstatic.com/firebasejs/10.12.2/firebase-firestore.js";

const firebaseConfig = {
  apiKey: "AIzaSyCAgLA_hZY6Hd9p-RsJZ3cuf2m7G86d-kY",
  authDomain: "najal-7ead0.firebaseapp.com",
  projectId: "najal-7ead0",
  storageBucket: "najal-7ead0.firebasestorage.app",
  messagingSenderId: "577997158265",
  appId: "1:577997158265:web:5fb14148b48480c352a1a8",
  measurementId: "G-C32C38KVCK"
};

export const app = initializeApp(firebaseConfig);
export const auth = getAuth(app);
export const db = getFirestore(app);

export {
  createUserWithEmailAndPassword,
  signInWithEmailAndPassword,
  signOut,
  onAuthStateChanged,
  doc,
  getDoc,
  setDoc,
  updateDoc,
  collection,
  getDocs,
  onSnapshot,
  serverTimestamp
};

/* البريد الحقيقي لـ Firebase Auth مبني من رقم الجوال + الصفة (يسمح بنفس رقم الجوال لعدة صفات) */
export function syntheticEmail(phone, role) {
  return `${phone}.${role}@najal.local`;
}
