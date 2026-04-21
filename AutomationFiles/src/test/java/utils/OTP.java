package utils;
import org.apache.commons.codec.binary.Base32;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.time.Instant;

public class OTP {
    public String genOTP(String secret) {
        try {
            Base32 base32 = new Base32();
            byte[] key = base32.decode(secret);
            byte[] base = ByteBuffer.allocate(8).order(ByteOrder.BIG_ENDIAN).putLong(Instant.now().getEpochSecond() / 30).array();
            //Mac hmacSha1 = Mac.getInstance("HmacSHA1");
            Mac Sha1 = Mac.getInstance("SHA1");
            Sha1.init(new SecretKeySpec(key, "SHA1"));
            byte[] hash = Sha1.doFinal(base);
            int o = hash[19] & 15;
            int header = ByteBuffer.wrap(hash, o, 4).order(ByteOrder.BIG_ENDIAN).getInt() & 0x7fffffff;
            String otp = String.format("%06d", header % 1000000);
            return otp;
        } catch (Exception e) {
            return "";
        }
    }
   }