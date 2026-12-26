const SDK_VERSION = "11.10.0";
const SDK_ROOT = `https://www.gstatic.com/firebasejs/${SDK_VERSION}`;

export async function connectFirebase(config) {
  const [appSdk, authSdk] = await Promise.all([
    import(`${SDK_ROOT}/firebase-app.js`),
    import(`${SDK_ROOT}/firebase-auth.js`),
  ]);
  const app = appSdk.initializeApp(config);
  const auth = authSdk.getAuth(app);
  await new Promise((resolve, reject) => {
    let unsubscribe;
    let unsubscribeWhenReady = false;
    const stopListening = () => {
      if (unsubscribe) unsubscribe();
      else unsubscribeWhenReady = true;
    };
    unsubscribe = authSdk.onAuthStateChanged(auth, () => {
      stopListening();
      resolve();
    }, reject);
    if (unsubscribeWhenReady) unsubscribe();
  });

  return {
    auth,
    get currentUser() { return auth.currentUser; },
    signIn: (email, password) => authSdk.signInWithEmailAndPassword(auth, email, password),
    createAccount: (email, password) => authSdk.createUserWithEmailAndPassword(auth, email, password),
    sendPasswordResetEmail: email => authSdk.sendPasswordResetEmail(auth, email),
    signOut: () => authSdk.signOut(auth),
  };
}
