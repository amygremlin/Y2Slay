/* Verify bounded firmware manifests using the platform's audited libcrypto.
 * No private signing key is installed on the console.
 */
#include <stdio.h>
#include <stdlib.h>
#include <openssl/evp.h>
#include <openssl/pem.h>

int main(int argc, char **argv) {
    FILE *key_file=NULL,*manifest_file=NULL,*sig_file=NULL;
    EVP_PKEY *key=NULL;EVP_MD_CTX *context=NULL;
    unsigned char manifest[262145],signature[385];size_t length=0,sig_length=0;
    int ok=0;
    if (argc!=4) {fprintf(stderr,"usage: update-verify PUBLIC_KEY MANIFEST SIGNATURE\n");return 2;}
    key_file=fopen(argv[1],"rb");manifest_file=fopen(argv[2],"rb");sig_file=fopen(argv[3],"rb");
    if (!key_file || !manifest_file || !sig_file) goto done;
    length=fread(manifest,1,sizeof(manifest),manifest_file);
    sig_length=fread(signature,1,sizeof(signature),sig_file);
    if (ferror(manifest_file) || ferror(sig_file) || length==0 || length>262144 || sig_length!=384) goto done;
    key=PEM_read_PUBKEY(key_file,NULL,NULL,NULL);
    if (!key || EVP_PKEY_base_id(key)!=EVP_PKEY_RSA || EVP_PKEY_bits(key)!=3072) goto done;
    context=EVP_MD_CTX_new();if (!context) goto done;
    if (EVP_DigestVerifyInit(context,NULL,EVP_sha256(),NULL,key)!=1) goto done;
    if (EVP_DigestVerifyUpdate(context,manifest,length)!=1) goto done;
    ok=EVP_DigestVerifyFinal(context,signature,sig_length)==1;
 done:
    if (context) EVP_MD_CTX_free(context);
    if (key) EVP_PKEY_free(key);
    if (key_file) fclose(key_file);
    if (manifest_file) fclose(manifest_file);
    if (sig_file) fclose(sig_file);
    if (!ok) fprintf(stderr,"Firmware manifest signature rejected\n");
    return ok?0:1;
}
