import type { ReactNode } from "react";
import { Button } from "./Button";
import { Modal } from "./Modal";

const KEY = "assistant_terms_accepted";
const VERSION = "2"; // raise it when the terms change, so they are shown again

export function termsAccepted(): boolean {
  try {
    return localStorage.getItem(KEY) === VERSION;
  } catch {
    return false;
  }
}

export function acceptTerms() {
  try {
    localStorage.setItem(KEY, VERSION);
  } catch {
    // storage may be disabled; the notice is then shown at every start
  }
}

function Section({ title, children }: { title: string; children: ReactNode }) {
  return (
    <section>
      <h3 className="mb-1 font-semibold">{title}</h3>
      {children}
    </section>
  );
}

const Out = ({ href, children }: { href: string; children: ReactNode }) => (
  <a href={href} target="_blank" rel="noopener noreferrer" className="font-medium text-brand underline underline-offset-3">
    {children}
  </a>
);

interface Props {
  model?: string;
  /** Set on the first start: the terms must be accepted before use. */
  onAccept?: () => void;
  onClose: () => void;
}

export function AboutDialog({ model, onAccept, onClose }: Props) {
  return (
    <Modal
      title={onAccept ? "Hoş geldiniz" : "Hakkında ve kullanım koşulları"}
      description={onAccept ? "Başlamadan önce bu kısa bilgilendirmeyi okuyun." : "Bilgisayarınızda çalışan Türkçe yapay zeka asistanı"}
      dismissible={!onAccept}
      onClose={onClose}
    >
      <div tabIndex={0} className="-mr-2 min-h-0 flex-1 space-y-4 overflow-y-auto pr-2 text-sm leading-relaxed text-ink-soft">
        <Section title="Yapay zeka bildirimi">
          <ul className="list-disc space-y-1 pl-5">
            <li>Bir insanla değil, yapay zeka ile yazışıyorsunuz. Yanıtlar otomatik üretilir.</li>
            <li>Yanıtlar hatalı, eksik, güncelliğini yitirmiş veya taraflı olabilir.</li>
            <li>Siyasi ve tarihi konulardaki yanıtlar kesin tespit değildir.</li>
            <li>Yanıtlar hukuk, sağlık, finans, vergi ve benzeri alanlarda uzman görüşünün yerine geçmez. Önemli kararlarda doğrulayın.</li>
          </ul>
        </Section>
        <Section title="Yapılmaması gerekenler">
          <p>
            Bu uygulamayı yasa dışı işler, dolandırıcılık veya kimliğe bürünme, zararlı yazılım ve siber saldırı, kişisel verilerin hukuka
            aykırı işlenmesi, nefret, şiddet, taciz ve ayrımcılık, çocuklara zarar veren içerik, yanıltıcı içerik ve seçim
            manipülasyonu veya başkalarının haklarını ihlal etmek için kullanamazsınız. Bilge lisansının ve kullanım koşullarının
            sınırlamaları sizin için de geçerlidir.
          </p>
        </Section>
        <Section title="Dosyalarınız ve gizlilik">
          <p>
            Mesajlarınız ve dosyalarınız bu bilgisayarda işlenir. Uygulama yalnızca seçtiğiniz klasöre
            erişir ve dosya değişikliklerini onayınıza sunar. Sohbetler bu bilgisayarda saklanır, “Geçmiş” bölümünden silebilirsiniz.
            Önemli dosyalarınızın yedeğini alın.
          </p>
          <p className="mt-1.5">
            İnternet varsayılan olarak kapalıdır. “İnternet” düğmesini açarsanız sorunuzdan çıkarılan yer adı, para birimi veya arama sözcükleri
            Open-Meteo, Frankfurter, OpenStreetMap rota hizmeti ya da Vikipedi’ye gönderilir; bu hizmetler IP adresinizi görebilir. Uygulama bir
            sorunun yanıtını bilmediğinde de Vikipedi’ye bakar; bu yüzden internet açıkken sorularınıza kişisel bilgi yazmayın. Dosyalarınız ve
            sohbet geçmişiniz gönderilmez. Harita bağlantıları yalnızca siz tıklarsanız açılır.
          </p>
        </Section>
        <Section title="Sorumluluk">
          <p>
            Uygulama “olduğu gibi” sunulur; kesintisiz, hatasız veya belirli bir amaca uygun olacağı garanti edilmez. Onayladığınız
            işlemler ve yanıtları nasıl kullandığınız sizin sorumluluğunuzdadır. Proje sahibi, kasıt ve ağır kusur ile yasaların
            sınırlanmasına izin vermediği haller dışında, kullanımdan doğan zararlardan sorumlu değildir.
          </p>
        </Section>
        <Section title="Proje sahibi ve haklar">
          <p>
            © 2026 <Out href="https://samettalhatozlu.github.io/">Samet Talha Tozlu</Out>. Uygulamanın özgün kodu ve arayüzü
            Samet Talha Tozlu'ya aittir. Temel model ve üçüncü taraf bileşenler kendi sahiplerine aittir ve kendi lisanslarıyla kullanılır.
            {model && <> Kullanılan model: {model}.</>}
          </p>
        </Section>
        <Section title="Built with Bilge · Bilge ile geliştirilmiştir">
          <p>
            Uygulamanın modeli, TÜBİTAK BİLGEM’in geliştirdiği Bilge-9B-base modelinin ince ayarla değiştirilmiş bir türevidir. Uygulama,
            TÜBİTAK veya TÜBİTAK BİLGEM’in resmi ürünü değildir; bu kurumlarca onaylanmamış, test edilmemiş, sertifikalandırılmamıştır
            ve desteklenmemektedir. Yanıtlar bu kurumların görüşü veya beyanı değildir.
          </p>
          <p className="mt-1.5 flex flex-wrap gap-x-4 gap-y-1">
            <Out href="https://bilge.gov.tr/license">Bilge lisansı ve marka politikası</Out>
            <Out href="https://bilge.gov.tr/terms-of-use/">Bilge kullanım koşulları</Out>
          </p>
        </Section>
      </div>
      <div className="flex justify-end">
        {onAccept ? (
          <Button variant="primary" size="md" onClick={onAccept}>
            Okudum, kabul ediyorum
          </Button>
        ) : (
          <Button variant="outline" size="md" onClick={onClose}>
            Kapat
          </Button>
        )}
      </div>
    </Modal>
  );
}
