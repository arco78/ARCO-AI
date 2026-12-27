package uz.arco.ai;

import android.app.Activity;
import android.content.Intent;
import android.hardware.camera2.CameraCharacteristics;
import android.hardware.camera2.CameraManager;
import android.net.Uri;
import android.os.BatteryManager;
import android.os.Bundle;
import android.speech.tts.TextToSpeech;
import android.provider.AlarmClock;
import android.provider.MediaStore;
import android.provider.Settings;
import android.speech.RecognizerIntent;
import android.widget.Button;
import android.widget.EditText;
import android.widget.LinearLayout;
import android.widget.TextView;
import java.util.ArrayList;
import java.util.Locale;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

public class MainActivity extends Activity {
    private TextView answer;
    private TextToSpeech voice;
    private boolean turkish;  // o'zbek ovozi yo'q telefonda turkcha ovoz o'qiydi

    @Override
    protected void onCreate(Bundle state) {
        super.onCreate(state);
        LinearLayout box = new LinearLayout(this);
        box.setOrientation(LinearLayout.VERTICAL);
        box.setPadding(48, 160, 48, 48);
        answer = new TextView(this);
        answer.setTextSize(22);
        answer.setText("Arco AI\nBuyruq bering: fonarik yoq, kamera och...");
        EditText input = new EditText(this);
        input.setHint("Buyruq yozing");
        box.addView(answer);
        box.addView(input);
        button(box, "Bajarish", () -> run(input.getText().toString()));
        button(box, "🎤 Gapirish", this::listen);
        button(box, "🔦 Fonarik yoqish", () -> run("fonarik yoq"));
        button(box, "Fonarik o'chirish", () -> run("fonarik o'chir"));
        button(box, "📷 Kamera", () -> run("kamera"));
        setContentView(box);

        voice = new TextToSpeech(this, status -> {
            if (status != TextToSpeech.SUCCESS) return;
            if (voice.setLanguage(new Locale("uz", "UZ")) < 0) {
                turkish = voice.setLanguage(new Locale("tr", "TR")) >= 0;
                if (!turkish) voice.setLanguage(Locale.getDefault());
            }
            say("Salom! Men Arco AI. Buyruq bering.");
        });
    }

    private void say(String text) {
        answer.setText(text);
        String spoken = text;
        if (turkish) {
            spoken = text.toLowerCase(Locale.ROOT).replace("o'", "ö").replace("g'", "ğ")
                    .replace("sh", "ş").replace("ch", "ç").replace("j", "c")
                    .replace("x", "h").replace("q", "k");
        }
        voice.speak(spoken, TextToSpeech.QUEUE_FLUSH, null, "arco");
    }

    @Override
    protected void onDestroy() {
        voice.shutdown();
        super.onDestroy();
    }

    private void button(LinearLayout box, String text, Runnable action) {
        Button b = new Button(this);
        b.setText(text);
        b.setOnClickListener(v -> action.run());
        box.addView(b);
    }

    private void listen() {
        Intent i = new Intent(RecognizerIntent.ACTION_RECOGNIZE_SPEECH);
        i.putExtra(RecognizerIntent.EXTRA_LANGUAGE_MODEL, RecognizerIntent.LANGUAGE_MODEL_FREE_FORM);
        i.putExtra(RecognizerIntent.EXTRA_LANGUAGE, "uz-UZ");
        try {
            startActivityForResult(i, 1);
        } catch (Exception e) {
            say("Ovoz tanish xizmati topilmadi");
        }
    }

    @Override
    protected void onActivityResult(int request, int result, Intent data) {
        if (request != 1 || data == null) return;
        ArrayList<String> words = data.getStringArrayListExtra(RecognizerIntent.EXTRA_RESULTS);
        if (words != null && !words.isEmpty()) run(words.get(0));
    }

    private void run(String command) {
        String t = command.toLowerCase(Locale.ROOT).replaceAll("[‘’ʻʼ`]", "'");
        Matcher number = Pattern.compile("\\d+").matcher(t);
        try {
            if (t.contains("salom")) {
                say(t.contains("assalom") ? "Va alaykum assalom! Qanday yordam beraman?"
                        : "Salom! Qanday yordam beraman?");
                return;
            }
            if (t.contains("isming") || t.contains("kimsan")) {
                say("Men Arco AI, sizning yordamchingizman.");
                return;
            }
            if (t.contains("fonar") || t.contains("chiroq")) {
                boolean on = !(t.contains("o'ch") || t.contains("uchir"));
                torch(on);
                say(on ? "Fonarik yondi" : "Fonarik o'chdi");
                return;
            }
            if (t.contains("kamera")) {
                startActivity(new Intent(MediaStore.INTENT_ACTION_STILL_IMAGE_CAMERA));
            } else if (t.contains("batare") || t.contains("zaryad")) {
                BatteryManager b = (BatteryManager) getSystemService(BATTERY_SERVICE);
                say("Batareya: " + b.getIntProperty(BatteryManager.BATTERY_PROPERTY_CAPACITY) + "%");
                return;
            } else if (t.contains("taymer") && number.find()) {
                startActivity(new Intent(AlarmClock.ACTION_SET_TIMER)
                        .putExtra(AlarmClock.EXTRA_LENGTH, Integer.parseInt(number.group()) * 60));
            } else if (t.contains("wifi") || t.contains("wi-fi")) {
                startActivity(new Intent(Settings.ACTION_WIFI_SETTINGS));
            } else if (t.contains("youtube")) {
                open("https://www.youtube.com/results?search_query=" + Uri.encode(t.replace("youtube", "").trim()));
            } else if (!t.trim().isEmpty()) {
                open("https://www.google.com/search?q=" + Uri.encode(command));
            }
            say("Xo'p, bajaraman");
        } catch (Exception e) {
            say("Bajarilmadi: " + e.getMessage());
        }
    }

    private void open(String url) {
        startActivity(new Intent(Intent.ACTION_VIEW, Uri.parse(url)));
    }

    private void torch(boolean on) throws Exception {
        CameraManager cameras = (CameraManager) getSystemService(CAMERA_SERVICE);
        for (String id : cameras.getCameraIdList()) {
            Boolean flash = cameras.getCameraCharacteristics(id).get(CameraCharacteristics.FLASH_INFO_AVAILABLE);
            if (flash != null && flash) {
                cameras.setTorchMode(id, on);
                return;
            }
        }
        throw new Exception("fonarik topilmadi");
    }
}
