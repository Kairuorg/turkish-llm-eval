// TR-MORPH v1 layer B: Zemberek surface segmentation (PREREGISTRATION.md Ek 1 #5).
// Reads one word per line on stdin; prints "word<TAB>seg<TAB>lexical" per analysis,
// where seg joins the non-empty morpheme surfaces with '-'. Unanalyzable words print "word<TAB>".
import java.io.BufferedReader;
import java.io.InputStreamReader;
import java.io.PrintStream;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.List;
import zemberek.morphology.TurkishMorphology;
import zemberek.morphology.analysis.SingleAnalysis;
import zemberek.morphology.analysis.WordAnalysis;

public class ZemSeg {
  public static void main(String[] args) throws Exception {
    TurkishMorphology morph = TurkishMorphology.builder().setLexicon(
        zemberek.morphology.lexicon.tr.TurkishDictionaryLoader.loadDefaultDictionaries())
        .disableCache().build();
    BufferedReader in = new BufferedReader(new InputStreamReader(System.in, StandardCharsets.UTF_8));
    PrintStream out = new PrintStream(System.out, true, "UTF-8");
    String word;
    while ((word = in.readLine()) != null) {
      word = word.strip();
      if (word.isEmpty()) continue;
      WordAnalysis wa = morph.analyze(word);
      if (wa.analysisCount() == 0) { out.println(word + "\t"); continue; }
      for (SingleAnalysis sa : wa) {
        List<String> parts = new ArrayList<>();
        for (SingleAnalysis.MorphemeData md : sa.getMorphemeDataList()) {
          if (!md.surface.isEmpty()) parts.add(md.surface);
        }
        out.println(word + "\t" + String.join("-", parts) + "\t" + sa.formatLong());
      }
    }
  }
}
