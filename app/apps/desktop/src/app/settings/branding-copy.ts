import type { BundledLocale } from '@/i18n'
import { redesignCopy } from '@/i18n/redesign-copy'

type RowCopy = [title: string, description: string]

interface BrandingCopy {
  title: string
  name: RowCopy
  logo: RowCopy
  background: RowCopy
  strength: RowCopy
  choose: string
  replace: string
  reset: string
  remove: string
  show: string
  yourPicture: string
  failed: string
}

const COPY: Record<BundledLocale, BrandingCopy> = {
  en: {
    title: 'Name, logo and background',
    name: ['App name', 'Shown in the sidebar, the window title and the app’s own messages.'],
    logo: ['Logo', 'Used in the sidebar, on the start screen and as the window and tray icon. A square picture works best.'],
    background: ['Background picture', 'Shown behind the app on any theme. The picture stays on this computer.'],
    strength: ['Picture visibility', 'Lower it if text gets hard to read.'],
    choose: 'Choose picture…',
    replace: 'Replace…',
    reset: 'Use default',
    remove: 'Remove',
    show: 'Show',
    yourPicture: 'Your picture',
    failed: 'That picture could not be used. Try a PNG, JPEG, WebP or SVG file.'
  },
  zh: {
    title: '名称、徽标和背景',
    name: ['应用名称', '显示在侧边栏、窗口标题和应用自身的消息中。'],
    logo: ['徽标', '用于侧边栏、启动画面以及窗口和托盘图标。方形图片效果最佳。'],
    background: ['背景图片', '在任何主题下显示于应用背后。图片只保存在这台电脑上。'],
    strength: ['图片可见度', '如果文字难以辨认，请调低。'],
    choose: '选择图片…',
    replace: '更换…',
    reset: '使用默认',
    remove: '移除',
    show: '显示',
    yourPicture: '你的图片',
    failed: '无法使用该图片。请尝试 PNG、JPEG、WebP 或 SVG 文件。'
  },
  'zh-hant': {
    title: '名稱、標誌與背景',
    name: ['應用程式名稱', '顯示在側邊欄、視窗標題和應用程式自身的訊息中。'],
    logo: ['標誌', '用於側邊欄、啟動畫面以及視窗和系統匣圖示。方形圖片效果最佳。'],
    background: ['背景圖片', '在任何主題下顯示於應用程式背後。圖片只保存在這台電腦上。'],
    strength: ['圖片可見度', '如果文字難以辨識，請調低。'],
    choose: '選擇圖片…',
    replace: '更換…',
    reset: '使用預設',
    remove: '移除',
    show: '顯示',
    yourPicture: '你的圖片',
    failed: '無法使用該圖片。請嘗試 PNG、JPEG、WebP 或 SVG 檔案。'
  },
  ja: {
    title: '名前・ロゴ・背景',
    name: ['アプリ名', 'サイドバー、ウィンドウのタイトル、アプリ自身のメッセージに表示されます。'],
    logo: ['ロゴ', 'サイドバー、起動画面、ウィンドウとトレイのアイコンに使われます。正方形の画像が最適です。'],
    background: ['背景画像', 'どのテーマでもアプリの背後に表示されます。画像はこのコンピューターにだけ保存されます。'],
    strength: ['画像の見え方', '文字が読みにくいときは下げてください。'],
    choose: '画像を選択…',
    replace: '変更…',
    reset: '標準に戻す',
    remove: '削除',
    show: '表示',
    yourPicture: 'あなたの画像',
    failed: 'この画像は使えませんでした。PNG、JPEG、WebP、SVG をお試しください。'
  },
  ar: {
    title: 'الاسم والشعار والخلفية',
    name: ['اسم التطبيق', 'يظهر في الشريط الجانبي وعنوان النافذة ورسائل التطبيق نفسه.'],
    logo: ['الشعار', 'يُستخدم في الشريط الجانبي وشاشة البدء وكأيقونة للنافذة وعلبة النظام. الصورة المربعة هي الأنسب.'],
    background: ['صورة الخلفية', 'تظهر خلف التطبيق مع أي سمة. تبقى الصورة على هذا الكمبيوتر.'],
    strength: ['وضوح الصورة', 'خفّضه إذا أصبحت قراءة النص صعبة.'],
    choose: 'اختيار صورة…',
    replace: 'استبدال…',
    reset: 'استخدام الافتراضي',
    remove: 'إزالة',
    show: 'إظهار',
    yourPicture: 'صورتك',
    failed: 'تعذّر استخدام هذه الصورة. جرّب ملف PNG أو JPEG أو WebP أو SVG.'
  },
  ru: {
    title: 'Название, логотип и фон',
    name: ['Название приложения', 'Видно на боковой панели, в заголовке окна и в сообщениях самого приложения.'],
    logo: ['Логотип', 'Используется на боковой панели, экране запуска и как значок окна и в трее. Лучше всего подходит квадратная картинка.'],
    background: ['Фоновая картинка', 'Видна за приложением в любой теме. Картинка остаётся на этом компьютере.'],
    strength: ['Заметность картинки', 'Уменьшите, если текст плохо читается.'],
    choose: 'Выбрать картинку…',
    replace: 'Заменить…',
    reset: 'Стандартный',
    remove: 'Убрать',
    show: 'Показать',
    yourPicture: 'Ваша картинка',
    failed: 'Не удалось использовать эту картинку. Попробуйте файл PNG, JPEG, WebP или SVG.'
  },
  fr: {
    title: 'Nom, logo et arrière-plan',
    name: ['Nom de l’application', 'Affiché dans la barre latérale, le titre de la fenêtre et les messages de l’application.'],
    logo: ['Logo', 'Utilisé dans la barre latérale, sur l’écran de démarrage et comme icône de la fenêtre et de la barre système. Une image carrée convient le mieux.'],
    background: ['Image d’arrière-plan', 'Affichée derrière l’application avec tous les thèmes. L’image reste sur cet ordinateur.'],
    strength: ['Visibilité de l’image', 'Réduisez-la si le texte devient difficile à lire.'],
    choose: 'Choisir une image…',
    replace: 'Remplacer…',
    reset: 'Par défaut',
    remove: 'Retirer',
    show: 'Afficher',
    yourPicture: 'Votre image',
    failed: 'Cette image n’a pas pu être utilisée. Essayez un fichier PNG, JPEG, WebP ou SVG.'
  },
  de: {
    title: 'Name, Logo und Hintergrund',
    name: ['App-Name', 'Erscheint in der Seitenleiste, im Fenstertitel und in den Meldungen der App.'],
    logo: ['Logo', 'Für die Seitenleiste, den Startbildschirm und das Fenster- und Tray-Symbol. Am besten eignet sich ein quadratisches Bild.'],
    background: ['Hintergrundfoto', 'Liegt bei jedem Design hinter der App. Das Bild bleibt auf diesem Computer.'],
    strength: ['Sichtbarkeit des Bildes', 'Verringern, wenn Text schwer lesbar wird.'],
    choose: 'Bild auswählen…',
    replace: 'Ersetzen…',
    reset: 'Standard verwenden',
    remove: 'Entfernen',
    show: 'Anzeigen',
    yourPicture: 'Dein Bild',
    failed: 'Dieses Bild konnte nicht verwendet werden. Versuche eine PNG-, JPEG-, WebP- oder SVG-Datei.'
  },
  es: {
    title: 'Nombre, logotipo y fondo',
    name: ['Nombre de la app', 'Aparece en la barra lateral, el título de la ventana y los mensajes de la propia app.'],
    logo: ['Logotipo', 'Se usa en la barra lateral, la pantalla de inicio y como icono de la ventana y de la bandeja. Lo ideal es una imagen cuadrada.'],
    background: ['Foto de fondo', 'Se muestra detrás de la app con cualquier tema. La imagen se queda en este ordenador.'],
    strength: ['Visibilidad de la imagen', 'Redúcela si cuesta leer el texto.'],
    choose: 'Elegir imagen…',
    replace: 'Cambiar…',
    reset: 'Usar el original',
    remove: 'Quitar',
    show: 'Mostrar',
    yourPicture: 'Tu imagen',
    failed: 'No se pudo usar esa imagen. Prueba con un archivo PNG, JPEG, WebP o SVG.'
  }
}

export const brandingCopy = redesignCopy('branding', COPY)
